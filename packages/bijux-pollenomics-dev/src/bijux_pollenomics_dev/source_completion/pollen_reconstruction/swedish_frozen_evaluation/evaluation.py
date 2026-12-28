"""Carry preparation and prediction custody into scoring and full readback."""

from __future__ import annotations

from contextlib import redirect_stdout
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from typing import Any

from bijux_pollenomics.core.filesystem import (
    BoundedInputTree,
    DirectoryAnchor,
    OwnedTreeWriter,
    read_regular_file,
)
from bijux_pollenomics.core.owned_tree import publish_new_output_tree
from bijux_pollenomics.evidence.source_custody import checked_directory

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ... import swedish_direct_pollen as scorer
from .. import swedish_scale_epochs
from ..swedish_score_review import _json_unique, review_scored_products
from .sources import RAW_ROOT, AuthorityInputs, QualifiedStudy, read_study

HISTORICAL = Path("docs/report/pollen-reconstruction/swedish-direct-pollen")
_POPULATION = "swedish-epd-four-site-points"
_EXECUTED_SCALE = "median-positive-pairwise-outer-training-wgs84-km"
_MAX_PRODUCT = 8 * 1024**2
_MAX_RESULT = 32 * 1024**2


def _hash(path: Path) -> str:
    return sha256(read_regular_file(path, max_bytes=_MAX_PRODUCT)).hexdigest()


def _json_bytes(content: dict[str, Any]) -> bytes:
    return (
        json.dumps(content, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()


def _snapshot(stage: Path, names: set[str]) -> dict[str, bytes]:
    with BoundedInputTree(stage, max_files=len(names), max_bytes=_MAX_RESULT) as inputs:
        if set(inputs.files) != names or set(inputs.directories) != {
            "",
            "predictions",
            "prepared",
        }:
            raise ValueError("Swedish score product namespace differs")
        files = {
            name: inputs.read(stage / name, max_bytes=_MAX_PRODUCT)
            for name in sorted(names)
        }
        inputs.check()
        return files


def _ranking(repository: Path, expanded_summary: bytes) -> tuple[dict[str, Any], bytes]:
    archive = swedish_scale_epochs.read_archived(repository)
    archived_path = repository / HISTORICAL / "summary.json"
    archived_raw = read_regular_file(archived_path, max_bytes=_MAX_PRODUCT)
    summary_pin = archive["protected_archived_inputs_sha256"][
        "swedish-direct-pollen/summary.json"
    ]
    if sha256(archived_raw).hexdigest() != summary_pin:
        raise ValueError("Historical published ranking authority differs")
    archived = _json_unique(archived_raw)
    expanded = _json_unique(expanded_summary)
    with StringIO(newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            (
                "population",
                "executed_scale",
                "metric",
                "rank",
                "candidate_id",
                "site_macro_loss",
            )
        )
        for population, scale, result in (
            (
                "historical-swedish-epd-three-site-points",
                "median-target-to-training-wgs84-km",
                archived,
            ),
            (_POPULATION, _EXECUTED_SCALE, expanded),
        ):
            for metric in ("site_macro_mae_fraction", "site_macro_hellinger"):
                previous, rank = None, 0
                for index, method in enumerate(
                    sorted(result, key=lambda key: result[key][metric]), 1
                ):
                    value = result[method][metric]
                    if value != previous:
                        rank = index
                    writer.writerow((population, scale, metric, rank, method, value))
                    previous = value
        ranking = stream.getvalue().encode()
    return {
        "path": str(HISTORICAL / "summary.json"),
        "sha256": summary_pin,
        "original_predictor_revision": archive["recorded_point_producer_revision"],
        "original_interval_revision": archive["recorded_interval_producer_revision"],
        "protected_archived_inputs_sha256": archive["protected_archived_inputs_sha256"],
        "point_score_inputs_sha256": archive["point_score_inputs_sha256"],
        "interval_score_inputs_sha256": archive["interval_score_inputs_sha256"],
    }, ranking


def _run(
    repository: Path, study: QualifiedStudy, stage: Path
) -> tuple[dict[str, Any], dict[str, bytes]]:
    scorer_source = Path(scorer.__file__).resolve().relative_to(repository)
    code = {
        relative: _hash(repository / relative)
        for relative in (
            scorer_source,
            scorer_source.with_name("swedish_site_identity.py"),
            scorer_source.with_name("swedish_owner_roster.py"),
            scorer_source.parent / "pollen_reconstruction/swedish_score_review.py",
            Path(__file__).resolve().relative_to(repository),
            Path(__file__).resolve().with_name("sources.py").relative_to(repository),
            Path(swedish_scale_epochs.__file__).resolve().relative_to(repository),
        )
    }
    stage.mkdir(mode=0o700)
    config = stage / "study-design.json"
    design = _json_bytes(study.config)
    config.write_bytes(design)
    targets = {
        dataset: spec["site_id"] for dataset, spec in study.config["sites"].items()
    }
    bins = set(study.config["common_age_bin_ids"])
    taxa = set(study.config["closed_taxa"])
    with redirect_stdout(StringIO()):
        scorer.prepare(repository / RAW_ROOT, stage, config)
        manifest_raw = read_regular_file(
            stage / "input-manifest.json", max_bytes=_MAX_PRODUCT
        )
        manifest = _json_unique(manifest_raw)
        if (
            not isinstance(manifest, dict)
            or manifest.get("source_files") != study.authority["raw_source_sha256"]
        ):
            raise ValueError(
                "Swedish scored cohort preparation used a different raw edition"
            )
        prepared_names = {
            dataset: f"prepared/dataset-{dataset}.json" for dataset in targets
        }
        preparation = {
            name: read_regular_file(stage / name, max_bytes=_MAX_PRODUCT)
            for name in (
                "cohort.csv",
                "exclusions.csv",
                "owner-config.json",
                "owner-roster.json",
                *prepared_names.values(),
            )
        }
        prepared = {
            dataset: sha256(preparation[name]).hexdigest()
            for dataset, name in prepared_names.items()
        }
        if (
            manifest.get("config_sha256") != sha256(design).hexdigest()
            or preparation["owner-config.json"] != design
            or manifest.get("owner_roster_sha256")
            != sha256(preparation["owner-roster.json"]).hexdigest()
            or manifest.get("prepared_profile_sha256") != prepared
            or manifest.get("runner_sha256") != code[scorer_source]
            or manifest.get("dataset_ids") != list(targets)
        ):
            raise ValueError(
                "Swedish score preparation differs from its manifest or design"
            )
        preparation["input-manifest.json"] = manifest_raw
        preparation["study-design.json"] = design
        frozen = {}
        for dataset, site in targets.items():
            # Files from this physical site are absent for the entire prediction call.
            withheld = {}
            for identity, owner in targets.items():
                if owner == site:
                    profile = stage / "prepared" / f"dataset-{identity}.json"
                    withheld[profile] = profile.rename(
                        stage / f".withheld-{identity}.json"
                    )
            try:
                scorer.predict(
                    dataset,
                    stage,
                    config,
                    manifest_sha256=sha256(manifest_raw).hexdigest(),
                )
                if any(
                    profile.exists() or profile.is_symlink() for profile in withheld
                ):
                    raise ValueError(
                        "Swedish held-out source appeared during prediction"
                    )
            finally:
                for profile, source in withheld.items():
                    source.rename(profile)
            frozen[dataset] = _hash(stage / "predictions" / f"dataset-{dataset}.json")
        scorer.score(
            stage,
            repository=repository,
            pins=scorer.ScoreInputPins(
                sha256(manifest_raw).hexdigest(), prepared, frozen
            ),
        )
    files = _snapshot(
        stage,
        {
            *preparation,
            *(f"predictions/dataset-{dataset}.json" for dataset in frozen),
            "scores.csv",
            "predictions-scored.csv",
            "summary.json",
            "REPORT.md",
        },
    )
    if any(files[name] != body for name, body in preparation.items()):
        raise ValueError("Swedish score preparation changed before final review")
    review_scored_products(
        files,
        frozen,
        targets,
        set(scorer.METHODS),
        bins,
        taxa,
        prepared,
    )
    archived, files["rankings.csv"] = _ranking(repository, files["summary.json"])
    return {
        "schema_version": "swedish-frozen-direct-pollen-evaluation.v1",
        "repository_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip(),
        "scope": "Prior-exposed direct observed-pollen comparison. No independent vegetation validation, LRA admission or national estimate.",
        "executing_code_sha256": {str(path): digest for path, digest in code.items()},
        "population": _POPULATION,
        "executed_scale": _EXECUTED_SCALE,
        "target_datasets_to_physical_sites": targets,
        "matched_age_bins": sorted(bins),
        "literal_taxa": sorted(taxa),
        "scored_method_dataset_bins": len(scorer.METHODS) * len(targets) * len(bins),
        "historical_summary": archived,
        "source_use": study.authority,
        "prepared_sha256": prepared,
        "prediction_sha256": frozen,
        "product_sha256": {
            name: sha256(body).hexdigest() for name, body in sorted(files.items())
        },
    }, files


def publish(repository: Path, authority: AuthorityInputs, output: Path) -> None:
    """Write new private scored products under repository artifacts."""
    destination = require_absent_artifact_output(repository, output)
    study = read_study(repository, authority)
    with (
        DirectoryAnchor(destination.parent) as parent,
        TemporaryDirectory(
            dir=destination.parent, prefix=".pollen-evaluation-"
        ) as temporary,
    ):
        envelope, files = _run(repository, study, Path(temporary) / "products")
        if read_study(repository, authority) != study:
            raise ValueError(
                "Swedish score source authority changed during computation"
            )
        files["evaluation.json"] = _json_bytes(envelope)
        reviewed = Path(temporary) / "reviewed"
        with OwnedTreeWriter(
            reviewed, max_bytes=_MAX_RESULT, max_files=len(files), private=True
        ) as writer:
            for name, body in files.items():
                writer.write_bytes(name, body)
            writer.validate_closed_attachment(reviewed)
            parent.check()
            publish_new_output_tree(
                final_output_root=destination, staging_output_root=reviewed
            )
            parent.check()
            writer.validate_closed_attachment(destination)


def verify(repository: Path, authority: AuthorityInputs, output: Path) -> None:
    """Reopen authorized inputs and refuse any changed result or declared identity."""
    output = checked_directory(output)
    if output == repository / "artifacts" or not output.is_relative_to(
        repository / "artifacts"
    ):
        raise ValueError(
            "Swedish score verification requires private repository artifacts"
        )
    study = read_study(repository, authority)
    with TemporaryDirectory(
        dir=output.parent, prefix=".pollen-evaluation-"
    ) as temporary:
        envelope, files = _run(repository, study, Path(temporary) / "products")
    if read_study(repository, authority) != study:
        raise ValueError("Swedish score authority changed during verification")
    files["evaluation.json"] = _json_bytes(envelope)
    if _snapshot(output, set(files)) != files:
        raise ValueError(
            "Swedish ranked score product differs from independent source replay"
        )
