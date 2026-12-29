"""Reconcile native Neotoma hierarchy rows with governed relational evidence."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
import hashlib
import json
from pathlib import Path

from bijux_pollenomics.core.filesystem.regular_inputs import BoundedInputTree
from bijux_pollenomics.evidence.sources.neotoma import (
    validate_neotoma_relational_materialization,
)
from bijux_pollenomics.evidence.sources.neotoma.validation import (
    RELATIONAL_MATERIALIZATION_MAX_BYTES,
    RELATIONAL_MATERIALIZATION_MAX_FILES,
)

from .production import _load_validated_raw_archive
from .relational.contracts import NATIVE_CONFLICT_SURFACES, TABLE_ID_FIELDS
from .relational.diagnostics import conflict_record
from .relational.identifiers import optional_source_id
from .source_ownership.native_dataset import native_dataset

SURFACES = (
    "sites",
    "collection_units",
    "datasets",
    "chronologies",
    "chronology_controls",
    "samples",
    "age_claims",
    "observations",
)
REPEATED_ROWS = frozenset({"age_claims", "observations"})


def _digest(value: object) -> str:
    content = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def _record(surface: str, parents: tuple[str, ...], payload: object) -> str:
    return _digest([surface, parents, payload])


def _object(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"Expected object: {label}")
    return value


def _array(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise ValueError(f"Expected array: {label}")
    return value


def _id(prefix: str, value: object) -> str:
    if value is None or isinstance(value, bool) or not str(value).strip():
        raise ValueError(f"Missing native {prefix} identifier")
    return f"neotoma:{prefix}:{value}"


def native_hierarchy(rows: Iterable[Mapping[str, object]]) -> dict[str, Counter[str]]:
    """Count source payloads in their native parent scope, including repeats."""
    found: dict[str, Counter[str]] = {surface: Counter() for surface in SURFACES}
    for download in rows:
        site = _object(download.get("site"), "site")
        site_id = _id("site", site.get("siteid"))
        found["sites"][
            _record(
                "sites",
                (site_id,),
                {
                    key: value
                    for key, value in site.items()
                    if key not in {"collectionunit", "dataset"}
                },
            )
        ] += 1
        unit = _object(site.get("collectionunit"), "collection unit")
        unit_id = _id("collection-unit", unit.get("collectionunitid"))
        found["collection_units"][
            _record(
                "collection_units",
                (site_id, unit_id),
                {
                    key: value
                    for key, value in unit.items()
                    if key not in {"dataset", "chronologies", "defaultchronology"}
                },
            )
        ] += 1
        dataset = _object(native_dataset(site), "dataset")
        dataset_id = _id("dataset", dataset.get("datasetid"))
        parents = (site_id, unit_id, dataset_id)
        found["datasets"][
            _record(
                "datasets",
                parents,
                {key: value for key, value in dataset.items() if key != "samples"},
            )
        ] += 1
        for wrapper_value in _array(unit.get("chronologies"), "chronologies"):
            wrapper = _object(wrapper_value, "chronology wrapper")
            chronology = _object(wrapper.get("chronology"), "chronology")
            raw_chronology_id = chronology.get("chronologyid")
            chronology_source_id = (
                None
                if isinstance(raw_chronology_id, (dict, list))
                else optional_source_id(raw_chronology_id)
            )
            chronology_key = chronology_source_id or (
                f"unidentified:{_digest(dict(chronology))[:20]}"
            )
            chronology_id = (
                f"neotoma:chronology:{unit['collectionunitid']}:{chronology_key}"
            )
            found["chronologies"][
                _record(
                    "chronologies",
                    (site_id, unit_id, chronology_id),
                    {
                        key: value
                        for key, value in chronology.items()
                        if key != "chroncontrols"
                    },
                )
            ] += 1
            for control in _array(chronology.get("chroncontrols"), "controls"):
                found["chronology_controls"][
                    _record(
                        "chronology_controls",
                        (site_id, unit_id, chronology_id),
                        control,
                    )
                ] += 1
        for sample_value in _array(dataset.get("samples"), "samples"):
            sample = _object(sample_value, "sample")
            sample_id = _id("sample", sample.get("sampleid"))
            sample_parents = (*parents, sample_id)
            found["samples"][
                _record(
                    "samples",
                    sample_parents,
                    {
                        key: value
                        for key, value in sample.items()
                        if key not in {"ages", "datum"}
                    },
                )
            ] += 1
            for age in _array(sample.get("ages"), "ages"):
                found["age_claims"][_record("age_claims", sample_parents, age)] += 1
            for datum in _array(sample.get("datum"), "datum"):
                found["observations"][
                    _record("observations", sample_parents, datum)
                ] += 1
    return found


def _surface_record(surface: str, row: Mapping[str, object]) -> str:
    parents = tuple(
        str(row[field])
        for field in ("site_id", "collection_unit_id", "dataset_id", "sample_id")
        if field in row
    )
    if surface == "sites":
        parents = (str(row["site_id"]),)
    elif surface in {"chronologies", "chronology_controls"}:
        parents = (
            str(row["site_id"]),
            str(row["collection_unit_id"]),
            str(row["chronology_id"]),
        )
    elif surface == "collection_units":
        parents = (str(row["site_id"]), str(row["collection_unit_id"]))
    elif surface == "age_claims":
        parents = (
            str(row["site_id"]),
            str(row["collection_unit_id"]),
            str(row["dataset_id"]),
            str(row["subject_id"]),
        )
    return _record(
        surface, parents, _object(row.get("source_payload"), "native source payload")
    )


def _conflict_variants(
    conflicts: Iterable[Mapping[str, object]],
) -> dict[str, dict[str, list[Mapping[str, object]]]]:
    by_surface: dict[str, dict[str, list[Mapping[str, object]]]] = {
        name: {} for name in SURFACES
    }
    for conflict in conflicts:
        kind = conflict.get("conflict_kind")
        surface = NATIVE_CONFLICT_SURFACES.get(str(kind))
        if surface is None:
            continue
        subject = conflict.get("subject_id")
        if not isinstance(subject, str) or subject in by_surface[surface]:
            raise ValueError(
                f"Invalid or repeated native conflict subject: {subject!r}"
            )
        detail = _object(conflict.get("detail"), "conflict detail")
        variants = [
            _object(variant, "conflict variant")
            for variant in _array(detail.get("variants"), "conflict variants")
        ]
        if (
            detail.get("resolution") != "canonical_minimum"
            or conflict.get("conflict_id")
            != conflict_record(str(kind), subject, detail)["conflict_id"]
            or len({_digest(variant) for variant in variants}) != len(variants)
            or len(variants) < 2
            or any(
                variant.get(TABLE_ID_FIELDS[surface]) != subject for variant in variants
            )
        ):
            raise ValueError(f"Invalid retained native conflict variants for {subject}")
        by_surface[surface][subject] = variants
    return by_surface


def _surface_records(
    surface: str,
    rows: Iterable[Mapping[str, object]],
    conflicts: Mapping[str, list[Mapping[str, object]]],
) -> tuple[Counter[str], Counter[str]]:
    accepted: Counter[str] = Counter()
    alternatives: Counter[str] = Counter()
    represented_subjects: set[str] = set()
    for row in rows:
        record = _surface_record(surface, row)
        accepted[record] += 1
        subject = str(row[TABLE_ID_FIELDS[surface]])
        if subject not in conflicts:
            continue
        variants = conflicts[subject]
        if _digest(row) not in {_digest(variant) for variant in variants}:
            raise ValueError(
                f"Accepted native row is absent from its variants: {subject}"
            )
        if any(
            variant.get(field) != row.get(field)
            for variant in variants
            for field in ("source_snapshot_id", "build_id")
        ):
            raise ValueError(
                f"Native conflict variants belong to another source: {subject}"
            )
        represented_subjects.add(subject)
        # The canonical row was counted above. Derived differences cannot
        # introduce another copy of the same native parent/payload occurrence.
        alternative_records = {
            _surface_record(surface, variant) for variant in variants
        }
        alternative_records.discard(record)
        alternatives.update(alternative_records)
    if represented_subjects != set(conflicts):
        raise ValueError(f"Native conflict has no accepted row on {surface}")
    return accepted, alternatives


def reconcile_hierarchy(
    native: Mapping[str, Counter[str]],
    surfaces: Mapping[str, Iterable[Mapping[str, object]]],
    conflicts: Iterable[Mapping[str, object]],
) -> dict[str, object]:
    """Match source values to accepted rows or retained conflict variants."""
    conflict_rows = _conflict_variants(conflicts)
    comparisons: dict[str, object] = {}
    all_match = True
    for surface in SURFACES:
        accepted, alternatives = _surface_records(
            surface, surfaces[surface], conflict_rows[surface]
        )
        retained = accepted + alternatives
        expected = native[surface]
        if surface in REPEATED_ROWS:
            missing_count = (expected - retained).total()
            unexpected_count = (retained - expected).total()
        else:
            missing_count = len(expected.keys() - retained.keys())
            unexpected_count = len(retained.keys() - expected.keys())
        match = missing_count == 0 and unexpected_count == 0
        all_match &= match
        comparisons[surface] = {
            "raw_rows": expected.total(),
            "raw_distinct_parent_payloads": len(expected),
            "accepted_rows": accepted.total(),
            "conflict_variant_rows": sum(map(len, conflict_rows[surface].values())),
            "missing_rows": missing_count,
            "unexpected_rows": unexpected_count,
            "match": match,
        }
    return {"match": all_match, "surfaces": comparisons}


def _read_validated_surfaces(
    root: Path,
    manifest: Mapping[str, object],
) -> dict[str, list[Mapping[str, object]]]:
    surface_manifest = _object(manifest["surfaces"], "surfaces")
    surfaces: dict[str, list[Mapping[str, object]]] = {}
    with BoundedInputTree(
        root,
        max_bytes=RELATIONAL_MATERIALIZATION_MAX_BYTES,
        max_files=RELATIONAL_MATERIALIZATION_MAX_FILES,
    ) as inputs:
        for surface in (*SURFACES, "conflicts"):
            surface_rows: list[Mapping[str, object]] = []
            spec = _object(surface_manifest[surface], surface)
            for part_value in _array(spec["parts"], f"{surface} parts"):
                part = _object(part_value, "part")
                raw = inputs.read(root / str(part["path"]))
                if hashlib.sha256(raw).hexdigest() != part["sha256"]:
                    raise ValueError(f"Validated Neotoma part changed: {part['path']}")
                payload = json.loads(raw)
                surface_rows.extend(_object(row, surface) for row in payload["rows"])
            surfaces[surface] = surface_rows
        inputs.check()
    return surfaces


def audit_neotoma_roundtrip(raw_root: Path, relational_root: Path) -> dict[str, object]:
    """Validate both archives and compare every nested native source payload."""
    archive = _load_validated_raw_archive(raw_root)
    rows, source_id = list(archive.rows), archive.source_snapshot_id
    root = relational_root.resolve()
    manifest = validate_neotoma_relational_materialization(root)
    if manifest["source_snapshot_id"] != source_id:
        raise ValueError("Raw and relational Neotoma source identities differ")
    surfaces = _read_validated_surfaces(root, manifest)
    result = reconcile_hierarchy(
        native_hierarchy(rows), surfaces, surfaces["conflicts"]
    )
    report: dict[str, object] = {
        "schema_version": "neotoma-native-roundtrip.v1",
        "source_snapshot_id": source_id,
        "materialization_sha256": manifest["materialization_sha256"],
        "raw_part_count": len(archive.part_digests),
        "download_count": len(rows),
        "status": "complete" if result["match"] else "refused",
        "reconciliation": result,
    }
    from .source_ownership.receipt import capture_marked_archive_dispositions

    owner_receipt, _ = capture_marked_archive_dispositions(raw_root, rows)
    if (
        owner_receipt is not None
        and owner_receipt.get("schema_version")
        == "neotoma-request-bound-dispositions.v2"
    ):
        report["status_scope"] = "strict_archive_and_selected_owner_correspondence"
        unresolved = sum(
            item.get("status") == "unresolved_inventory"
            for item in owner_receipt["dispositions"]
        )
        if unresolved or (
            owner_receipt["accepted_dataset_count"]
            != owner_receipt["selected_dataset_count"]
        ):
            report["status"] = "refused"
        report["selected_owner_correspondence"] = {
            "selected_datasets": None
            if unresolved
            else owner_receipt["selected_dataset_count"],
            "identified_selected_datasets": owner_receipt["selected_dataset_count"],
            "unresolved_inventory_occurrences": unresolved,
            "strict_archive_datasets": owner_receipt["archived_dataset_count"],
            "accepted_datasets": owner_receipt["accepted_dataset_count"],
            "scientific_admission": "not_asserted",
        }
    return report
