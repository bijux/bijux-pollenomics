"""Retain original Swedish direct-pollen stages and publish computed files only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity
from bijux_pollenomics_dev.ci.report_rebuild.qualified_sources import _regular_path
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_score_review import (
    _csv_rows,
    _json_unique,
    review_scored_products,
)
from bijux_pollenomics_dev.source_completion.swedish_direct_pollen import _dataset_specs
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import (
    SCHEMA as OWNER_ROSTER_SCHEMA,
)
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import (
    _design_site,
    owner_roster,
    validate_source_sample_roster,
)

FAMILY = Path("docs/report/pollen-reconstruction/swedish-direct-pollen")
RAW = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads")
ORIGINAL = Path(
    "packages/bijux-pollenomics-dev/src/"
    "bijux_pollenomics_dev/source_completion/swedish_direct_pollen.py"
)
OWNER_SOURCE = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_owner_roster.py"
)
ADMISSION_SOURCES = (
    OWNER_SOURCE,
    ORIGINAL.with_name("swedish_site_identity.py"),
    ORIGINAL.parent / "pollen_reconstruction/swedish_score_review.py",
)
SOURCE_INPUTS = (RAW / "part-004.json", RAW / "part-008.json", FAMILY / "config.json")
PREPARED = (
    "cohort.csv",
    "exclusions.csv",
    "input-manifest.json",
    "prepared/dataset-19913.json",
    "prepared/dataset-53995.json",
    "prepared/dataset-54001.json",
)
PRODUCTS = (
    *PREPARED,
    "predictions/site-13338.json",
    "predictions/site-28869.json",
    "predictions/site-28872.json",
    "predictions-scored.csv",
    "scores.csv",
    "summary.json",
)
STAGE_FILES = (*PRODUCTS, "REPORT.md")
TARGETS = {"19913": "13338", "53995": "28869", "54001": "28872"}
METHODS = {
    "training_mean",
    "nearest_site",
    "inverse_distance_squared",
    "clr_rbf_ridge",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run(
    repository: Path,
    stage: Path,
    command: str,
    target: str | None = None,
    manifest_sha256: str | None = None,
) -> None:
    roots = (
        repository / "packages/bijux-pollenomics-dev/src",
        repository / "packages/bijux-pollenomics/src",
        repository / "packages/bijux-pollenomics-lra/src",
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(str(root) for root in roots)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    argv = [
        sys.executable,
        "-B",
        "-m",
        "bijux_pollenomics_dev.source_completion.swedish_direct_pollen",
        command,
    ]
    if command == "prepare":
        argv += [
            "--data-root",
            str(repository / RAW),
            "--workdir",
            str(stage),
            "--config",
            str(repository / FAMILY / "config.json"),
        ]
    elif command == "predict" and target is not None and manifest_sha256 is not None:
        argv += [
            "--target-dataset-id",
            target,
            "--workdir",
            str(stage),
            "--config",
            str(repository / FAMILY / "config.json"),
            "--expected-manifest-sha256",
            manifest_sha256,
        ]
    elif command == "score" and manifest_sha256 is not None:
        argv += [
            "--workdir",
            str(stage),
            "--expected-manifest-sha256",
            manifest_sha256,
        ]
    else:
        raise ValueError("Swedish direct-pollen original route differs")
    print(
        json.dumps(
            {"original_stage": command, "target_dataset_id": target, "argv": argv}
        ),
        flush=True,
    )
    subprocess.run(argv, cwd=repository, env=env, check=True, timeout=600)


def _files(stage: Path, expected: tuple[str, ...] = STAGE_FILES) -> dict[str, Path]:
    if not stage.is_dir() or stage.is_symlink() or stage.resolve() != stage:
        raise ValueError("Swedish direct-pollen stage must be a real directory")
    files: dict[str, Path] = {}
    directories: set[str] = set()
    for path in stage.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("Swedish direct-pollen stage contains an unsafe path")
        relative = path.relative_to(stage).as_posix()
        if path.is_file():
            files[relative] = path
        else:
            directories.add(relative)
    if set(files) != set(expected) or directories != {"prepared", "predictions"}:
        raise ValueError("Swedish direct-pollen stage file population differs")
    return files


def _review_prepared(repository: Path, prepared: dict[str, bytes]) -> None:
    manifest = _json_unique(prepared["input-manifest.json"])
    config = _json_unique((repository / FAMILY / "config.json").read_bytes())
    owner_mode = config.get("owner_roster_schema") == OWNER_ROSTER_SCHEMA
    targets = config["sites"] if owner_mode else TARGETS
    source_parts = (
        sorted({spec["part"] for spec in _dataset_specs(config).values()})
        if owner_mode
        else ["part-004.json", "part-008.json"]
    )
    if (
        manifest.get("schema_version")
        != (
            "swedish-direct-pollen-input-manifest.v2"
            if owner_mode
            else "swedish-direct-pollen-input-manifest.v1"
        )
        or manifest.get("source_files")
        != {name: _sha(_regular_path(repository / RAW / name)) for name in source_parts}
        or manifest.get("config_sha256")
        != _sha(_regular_path(repository / FAMILY / "config.json"))
        or manifest.get("runner_sha256") != _sha(_regular_path(repository / ORIGINAL))
        or manifest.get("dataset_ids") != list(targets)
        or manifest.get("age_bin_width_cal_bp") != 500
        or tuple(manifest.get("taxon_denominator", ())) != tuple(config["closed_taxa"])
        or len(config["closed_taxa"]) != 16
        or len(config["common_age_bin_ids"]) != 13
    ):
        raise ValueError("Swedish direct-pollen fresh preparation source differs")
    if manifest.get("prepared_profile_sha256") != {
        dataset: hashlib.sha256(
            prepared[f"prepared/dataset-{dataset}.json"]
        ).hexdigest()
        for dataset in targets
    }:
        raise ValueError("Swedish prepared source files differ from their manifest")
    sites = manifest.get("source_site_metadata")
    if not isinstance(sites, dict) or set(sites) != set(targets):
        raise ValueError("Swedish prepared source site metadata roster differs")
    profiles = {
        dataset: _json_unique(prepared[f"prepared/dataset-{dataset}.json"])
        for dataset in targets
    }
    validate_source_sample_roster(manifest.get("source_sample_roster"), profiles)
    for dataset, site in sites.items():
        profile = profiles[dataset]
        if any(
            site.get(field) != profile.get(field)
            for field in (
                "site_id",
                "record_id",
                "group_id",
                "latitude",
                "longitude",
                "chronology_id",
            )
        ):
            raise ValueError("Swedish prepared source site metadata differs")
    if owner_mode and (
        hashlib.sha256(prepared["owner-roster.json"]).hexdigest()
        != manifest.get("owner_roster_sha256")
        or prepared["owner-config.json"]
        != (repository / FAMILY / "config.json").read_bytes()
    ):
        raise ValueError("Swedish prepared owner roster identity differs")


def _review_results(
    repository: Path,
    files: dict[str, bytes],
    frozen: dict[str, str],
    prepared: dict[str, str] | None = None,
) -> None:
    config = _json_unique((repository / FAMILY / "config.json").read_bytes())
    bins = {int(value) for value in config["common_age_bin_ids"]}
    taxa = set(config["closed_taxa"])
    owner_mode = config.get("owner_roster_schema") == OWNER_ROSTER_SCHEMA
    targets = (
        {dataset: entry["site_id"] for dataset, entry in config["sites"].items()}
        if owner_mode
        else TARGETS
    )
    if owner_mode:
        manifest = _json_unique(files["input-manifest.json"])
        if (
            hashlib.sha256(files["owner-roster.json"]).hexdigest()
            != manifest.get("owner_roster_sha256")
            or files["owner-config.json"]
            != (repository / FAMILY / "config.json").read_bytes()
            or owner_roster(
                {
                    dataset: _json_unique(files[f"prepared/dataset-{dataset}.json"])
                    for dataset in targets
                },
                {str(value) for value in bins},
            )
            != _json_unique(files["owner-roster.json"])
        ):
            raise ValueError("Swedish owner roster source differs")
    cohort = _csv_rows(files["cohort.csv"], "cohort.csv")
    if (
        len(cohort) != len(targets)
        or {row["neotoma_dataset_id"] for row in cohort} != set(targets)
        or any(
            row["neotoma_site_id"] != targets[row["neotoma_dataset_id"]]
            for row in cohort
        )
        or any(
            _json_unique(files[f"prepared/dataset-{dataset_id}.json"]).get("site_id")
            != site_id
            for dataset_id, site_id in targets.items()
        )
    ):
        raise ValueError("Swedish direct-pollen prepared site population differs")
    for dataset_id, site_id in targets.items():
        profile = _json_unique(files[f"prepared/dataset-{dataset_id}.json"])
        _design_site(config["sites"][dataset_id], profile, dataset_id)
        prediction_path = (
            f"predictions/dataset-{dataset_id}.json"
            if owner_mode
            else f"predictions/site-{site_id}.json"
        )
        prediction = _json_unique(files[prediction_path])
        rows = prediction["predictions"]
        expected_training = (
            {item for item, owner in targets.items() if owner != site_id}
            if owner_mode
            else set(targets) - {dataset_id}
        )
        if (
            prediction.get("target_dataset_id") != dataset_id
            or prediction.get("target_site_id") != site_id
            or len(rows) != len(METHODS) * len(bins)
            or len(prediction["fit_records"]) != len(METHODS) * len(bins)
            or {(row["candidate_id"], int(row["bin_id"])) for row in rows}
            != {(method, bin_id) for method in METHODS for bin_id in bins}
            or any(
                row["target_outcome_input"]
                != "target count profile was not opened by this prediction process"
                for row in rows
            )
            or any(set(row["predicted_fractions"]) != taxa for row in rows)
            or any(
                set(row["training_dataset_ids"]) != expected_training for row in rows
            )
        ):
            raise ValueError(
                "Swedish direct-pollen held-out prediction population differs"
            )
    scores = _csv_rows(files["scores.csv"], "scores.csv")
    scored = _csv_rows(files["predictions-scored.csv"], "predictions-scored.csv")
    summary = _json_unique(files["summary.json"])
    expected_keys = {
        (method, dataset_id, bin_id)
        for method in METHODS
        for dataset_id in targets
        for bin_id in bins
    }
    score_keys = {
        (row["candidate_id"], row["target_dataset_id"], int(row["bin_id"]))
        for row in scores
    }
    scored_keys = {
        (
            row["candidate_id"],
            row["target_dataset_id"],
            int(row["bin_id"]),
            row["taxon"],
        )
        for row in scored
    }
    if (
        len(scores) != len(METHODS) * len(targets) * len(bins)
        or len(scored) != len(METHODS) * len(targets) * len(bins) * len(taxa)
        or {row["candidate_id"] for row in scores} != METHODS
        or {row["target_dataset_id"] for row in scores} != set(targets)
        or {int(row["bin_id"]) for row in scores} != bins
        or score_keys != expected_keys
        or scored_keys
        != {
            (method, dataset_id, bin_id, taxon)
            for method, dataset_id, bin_id in expected_keys
            for taxon in taxa
        }
        or any(row["status"] != "scored" for row in scores)
        or any(
            row["prediction_sha256"] != frozen[row["target_dataset_id"]]
            for row in scores
        )
        or set(summary) != METHODS
        or any(
            value["attempted"] != len(targets) * len(bins)
            or value["scored"] != len(targets) * len(bins)
            for value in summary.values()
        )
    ):
        raise ValueError(
            "Swedish direct-pollen score denominator or prediction identity differs"
        )
    review_scored_products(files, frozen, targets, METHODS, bins, taxa, prepared)


def run(repository: Path, output: Path) -> dict[str, Any]:
    """Run original prepare, three withheld predicts, then score into artifacts."""
    repository = _regular_path(repository, directory=True)
    destination = require_absent_artifact_output(repository, output)
    if (
        destination.parent.name != "producer-output"
        or destination.name != "source-products"
    ):
        raise ValueError("Swedish direct-pollen result destination differs")
    stage = destination.parent.parent / "retained-work"
    if stage.exists() or stage.is_symlink():
        raise ValueError("Swedish direct-pollen stage destination already exists")
    config = _json_unique((repository / FAMILY / "config.json").read_bytes())
    owner_mode = config.get("owner_roster_schema") == OWNER_ROSTER_SCHEMA
    targets = (
        {dataset: entry["site_id"] for dataset, entry in config["sites"].items()}
        if owner_mode
        else TARGETS
    )
    prepared_names = (
        (
            "cohort.csv",
            "exclusions.csv",
            "input-manifest.json",
            "owner-roster.json",
            "owner-config.json",
            *(f"prepared/dataset-{dataset}.json" for dataset in targets),
        )
        if owner_mode
        else PREPARED
    )
    products = (
        (
            *prepared_names,
            *(f"predictions/dataset-{dataset}.json" for dataset in targets),
            "predictions-scored.csv",
            "scores.csv",
            "summary.json",
        )
        if owner_mode
        else PRODUCTS
    )
    stage_files = (*products, "REPORT.md")
    source_inputs = (
        (
            *tuple(
                RAW / part
                for part in sorted(
                    {spec["part"] for spec in _dataset_specs(config).values()}
                )
            ),
            FAMILY / "config.json",
        )
        if owner_mode
        else SOURCE_INPUTS
    )
    inputs = {
        path.as_posix(): _regular_path(repository / path)
        for path in (*source_inputs, ORIGINAL, *ADMISSION_SOURCES)
    }
    before = producer_input_identity(inputs, repository)
    _run(repository, stage, "prepare")
    prepared_snapshot = {
        name: _regular_path(stage / name).read_bytes() for name in prepared_names
    }
    _review_prepared(repository, prepared_snapshot)
    manifest_sha256 = hashlib.sha256(
        prepared_snapshot["input-manifest.json"]
    ).hexdigest()
    prepared = {
        dataset_id: hashlib.sha256(
            prepared_snapshot[f"prepared/dataset-{dataset_id}.json"]
        ).hexdigest()
        for dataset_id in targets
    }
    frozen: dict[str, str] = {}
    for dataset_id, site_id in targets.items():
        withheld_ids = (
            [item for item, owner in targets.items() if owner == site_id]
            if owner_mode
            else [dataset_id]
        )
        moved: list[tuple[Path, Path, str]] = []
        try:
            for withheld_id in withheld_ids:
                target = _regular_path(stage / f"prepared/dataset-{withheld_id}.json")
                withheld = stage / f".withheld-dataset-{withheld_id}.json"
                if withheld.exists() or withheld.is_symlink():
                    raise ValueError("Swedish direct-pollen target custody differs")
                target_sha = _sha(target)
                target.rename(withheld)
                moved.append((target, withheld, target_sha))
            _run(
                repository,
                stage,
                "predict",
                dataset_id,
                manifest_sha256,
            )
            if any(
                target.exists() or target.is_symlink() or _sha(withheld) != target_sha
                for target, withheld, target_sha in moved
            ):
                raise ValueError(
                    "Swedish direct-pollen withheld target was opened or altered"
                )
        finally:
            for target, withheld, _ in moved:
                if (
                    not target.exists()
                    and withheld.is_file()
                    and not withheld.is_symlink()
                ):
                    withheld.rename(target)
        prediction_name = (
            f"dataset-{dataset_id}.json" if owner_mode else f"site-{site_id}.json"
        )
        prediction = _regular_path(stage / "predictions" / prediction_name)
        frozen[dataset_id] = _sha(prediction)
    _run(repository, stage, "score", manifest_sha256=manifest_sha256)
    if prepared != {
        dataset_id: _sha(_regular_path(stage / f"prepared/dataset-{dataset_id}.json"))
        for dataset_id in targets
    }:
        raise ValueError(
            "Swedish direct-pollen prepared observation changed during scoring"
        )
    if frozen != {
        dataset_id: _sha(
            _regular_path(
                stage
                / "predictions"
                / (
                    f"dataset-{dataset_id}.json"
                    if owner_mode
                    else f"site-{site_id}.json"
                )
            )
        )
        for dataset_id, site_id in targets.items()
    }:
        raise ValueError("Swedish direct-pollen prediction changed after scoring")
    files = {
        name: path.read_bytes() for name, path in _files(stage, stage_files).items()
    }
    if any(files[name] != prepared_snapshot[name] for name in prepared_names):
        raise ValueError("Swedish direct-pollen prepared snapshot differs")
    _review_results(repository, files, frozen, prepared)
    if producer_input_identity(inputs, repository) != before:
        raise ValueError("Swedish direct-pollen original source changed during run")
    destination.mkdir()
    for relative in products:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[relative])
        if _sha(target) != hashlib.sha256(files[relative]).hexdigest():
            raise ValueError("Swedish direct-pollen copied product differs")
    result = {
        "schema_version": "swedish-direct-pollen-source-consumer.v1",
        "source_identity": before,
        "complete_stage_sha256": {
            path: hashlib.sha256(value).hexdigest()
            for path, value in sorted(files.items())
        },
        "result_sha256": {
            path: hashlib.sha256(files[path]).hexdigest() for path in products
        },
        "frozen_prediction_sha256": frozen,
        "scope": "Previously exposed three-site observed-pollen development comparison; no LRA or independent vegetation validation.",
    }
    print(json.dumps(result, sort_keys=True), flush=True)
    return result


def main() -> None:
    """Expose the fixed source route with a required absent artifact output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.repository, args.output)


if __name__ == "__main__":
    main()
