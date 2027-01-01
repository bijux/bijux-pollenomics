"""Actual train-only REVEALS/LOVE batches and strictly reopened compositions."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from ...lra.api import LRABatchItem, LRABatchLimits, read_lra_product, run_lra_batch
from ...lra.outputs.publication import LRAProduct
from ..contracts import (
    Fold,
    TrainingAdmission,
    ValidationRefusal,
    finite_number,
    manifest_sha256,
)
from ..metrics import closed_composition
from .configuration import (
    ExperimentScope,
    ExperimentSite,
    SourceExperimentSpec,
    object_list,
    object_mapping,
)
from .inputs import make_request


@dataclass(frozen=True)
class FoldFits:
    """Observed training fits with regional anchor kept in outer training ancestry."""

    anchor: ExperimentSite
    predictors: tuple[ExperimentSite, ...]
    compositions: dict[str, dict[str, float]]
    regional_cover: tuple[float, ...]
    fit_identities: tuple[dict[str, object], ...]
    operational_batch: dict[str, object]


def _table(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        if not fields or len(set(fields)) != len(fields):
            raise ValidationRefusal("invalid_reconstruction_table", str(path))
        rows = list(reader)
    if not rows:
        raise ValidationRefusal("empty_reconstruction_table", str(path))
    return rows


def reconstruct_fold(
    spec: ExperimentScope,
    fold: Fold,
    group_by_record: dict[str, str],
    *,
    input_root: Path,
    cache_root: Path,
    report_root: Path,
    workers: int,
    training_admission: TrainingAdmission | None = None,
    consumed_pollen: set[str] | None = None,
    consumed_geometry: set[str] | None = None,
) -> FoldFits:
    """Use one declared eligible physical basin, never pooled counts/mean geometry."""
    if training_admission is not None:
        training_admission.validate(fold)
        if group_by_record != dict(training_admission.record_groups):
            raise ValidationRefusal(
                "training_identity_mismatch",
                "Group ownership differs from admitted original Fold",
            )
    training_records = (
        fold.train_record_ids
        if training_admission is None
        else training_admission.admitted_record_ids
    )
    by_record = {site.record.record_id: site for site in spec.sites}
    eligible = [
        record for record in spec.regional_priority if record in training_records
    ]
    if not eligible:
        raise ValidationRefusal("missing_regional_anchor", fold.fold_id)
    anchor = by_record[eligible[0]]
    targets = spec.target_record_ids if isinstance(spec, SourceExperimentSpec) else None
    if targets is not None and not set(fold.test_record_ids) <= set(targets):
        raise ValidationRefusal("regional_only_target", fold.fold_id)
    anchor_group = group_by_record[anchor.record.record_id]
    predictors = tuple(
        by_record[record]
        for record in training_records
        if group_by_record[record] != anchor_group
        and (targets is None or record in targets)
    )
    if not predictors or (training_admission is not None and len(predictors) < 2):
        raise ValidationRefusal("missing_local_predictors", fold.fold_id)
    if targets is not None and set(targets) != set(by_record) and len(predictors) < 2:
        raise ValidationRefusal(
            "missing_local_predictors",
            "Explicit regional-source predictions require two local training groups",
        )
    if len({group_by_record[record] for record in training_records}) != len(
        training_records
    ):
        raise ValidationRefusal(
            "unsupported_multi_record_group",
            "A reviewed within-group observation selection is required",
        )
    items = [
        LRABatchItem(
            site.record.record_id,
            make_request(
                spec,
                site,
                anchor,
                fold,
                input_root,
                consumed_pollen=consumed_pollen,
                consumed_geometry=consumed_geometry,
            ),
        )
        for site in predictors
    ]
    batch = run_lra_batch(
        items,
        input_root=input_root,
        cache_root=cache_root,
        report_root=report_root,
        limits=LRABatchLimits(max_workers=workers, max_items=len(items)),
    )
    if batch.interrupted:
        raise ValidationRefusal("experiment_interrupted", str(report_root))
    if not batch.all_items_completed:
        # Durable per-item diagnostics remain in the owned batch receipt.
        raise ValidationRefusal("training_reconstruction_incomplete", str(report_root))
    compositions: dict[str, dict[str, float]] = {}
    identities = []
    common_regional: tuple[float, ...] | None = None
    for item, declared in zip(batch.items, items, strict=True):
        if item.product is None:
            raise ValidationRefusal("missing_training_product", item.item_id)
        product = item.product
        request = declared.payload()
        composition, regional, extracted = extract_reconstruction(
            product, request, spec
        )
        compositions[group_by_record[item.item_id]] = composition
        if common_regional is not None and regional != common_regional:
            raise ValidationRefusal(
                "inconsistent_regional_reconstruction",
                "Deterministic shared anchor differs across fits",
            )
        common_regional = regional
        if training_admission is not None:
            site = by_record[item.item_id]
            extracted["request_template_sha256"] = manifest_sha256(spec.template())
            extracted["source_references"] = {
                "local_raw": {"path": site.raw.path, "sha256": site.raw.sha256},
                "local_geometry": {
                    "path": site.geometry.path,
                    "sha256": site.geometry.sha256,
                },
                "regional_raw": {"path": anchor.raw.path, "sha256": anchor.raw.sha256},
                "regional_geometry": {
                    "path": anchor.geometry.path,
                    "sha256": anchor.geometry.sha256,
                },
            }
        identities.append(
            {
                "record_id": item.item_id,
                "group_id": group_by_record[item.item_id],
                "request_sha256": item.request_sha256,
                **extracted,
            }
        )
    if common_regional is None:
        raise ValidationRefusal("missing_regional_reconstruction", fold.fold_id)
    return FoldFits(
        anchor,
        predictors,
        compositions,
        common_regional,
        tuple(identities),
        batch.as_dict(),
    )


def extract_reconstruction(
    product: LRAProduct, request: dict[str, object], spec: ExperimentScope
) -> tuple[dict[str, float], tuple[float, ...], dict[str, object]]:
    """Reopen and extract actual paired numerical output without clipping or normalization."""
    captured = LRABatchItem("reconstruction", request)
    request = captured.payload()
    verified = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    manifest = verified.manifest()
    if manifest["request_sha256"] != captured.request_sha256:
        raise ValidationRefusal(
            "reconstruction_request_mismatch", str(product.directory)
        )
    taxa = tuple(str(value) for value in object_list(spec.template()["taxa"], "taxa"))
    local_rows = _table(product.directory / "numerical/local_love/cover_mean.csv")
    if len(local_rows) != spec.local_ring_count:
        raise ValidationRefusal(
            "reconstruction_radius_mismatch", str(product.directory)
        )
    rings = [
        object_mapping(item, "ring") for item in object_list(request["rings"], "rings")
    ]
    configuration = object_mapping(request["configuration"], "configuration")
    love = object_mapping(configuration["love"], "love")
    profile = love.get("ring_identity_profile", "legacy-radius-v1")
    selected_rings = rings[: spec.local_ring_count]
    if profile == "ordered-ring-id-v1":
        geometry = _table(
            product.directory / "numerical/local_love/aux_ring_geometry.csv"
        )
        if len(geometry) != len(rings):
            raise ValidationRefusal(
                "reconstruction_radius_mismatch", str(product.directory)
            )
        for position, (item, ring) in enumerate(zip(geometry, rings, strict=True)):
            if (
                set(item)
                != {"ring_id", "inner_m", "outer_m", "mean_m", "within_max_ring"}
                or item["ring_id"] != f"ring_{position + 1}"
                or any(
                    finite_number(float(item[key])) != finite_number(ring[key])
                    for key in ("inner_m", "outer_m", "mean_m")
                )
                or item["within_max_ring"] != str(position < spec.local_ring_count)
            ):
                raise ValidationRefusal(
                    "reconstruction_radius_mismatch", str(product.directory)
                )
        valid_rows = all(
            set(item) == {"ring_id", *taxa}
            and item["ring_id"] == f"ring_{position + 1}"
            for position, item in enumerate(local_rows)
        )
    elif profile == "legacy-radius-v1":
        valid_rows = all(
            set(item) == {"index", *taxa}
            and finite_number(float(item["index"])) == finite_number(ring["mean_m"])
            for item, ring in zip(local_rows, selected_rings, strict=True)
        )
    else:
        valid_rows = False
    if not valid_rows:
        raise ValidationRefusal(
            "reconstruction_radius_mismatch", str(product.directory)
        )
    row = local_rows[-1]
    ring = selected_rings[-1]
    composition = closed_composition(
        {taxon: finite_number(float(row[taxon])) for taxon in taxa}
    )
    regional_rows = _table(
        product.directory / "numerical/regional_reveals/reconstruction.csv"
    )
    if len(regional_rows) != 1:
        raise ValidationRefusal("regional_reconstruction_shape", str(product.directory))
    regional = tuple(
        finite_number(float(regional_rows[0][taxon + ".mean"])) / 100 for taxon in taxa
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    extracted: dict[str, object] = {
        "scientific_content_sha256": verified.product.scientific_content_sha256,
        "scientific_identity_sha256": manifest_sha256(manifest["scientific_identity"]),
        "source_radius_label_m": finite_number(ring["mean_m"]),
        "local_support_radius_m": finite_number(ring["outer_m"]),
        "support_profile": spec.support_profile,
        "composition": composition,
    }
    return composition, regional, extracted
