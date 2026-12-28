"""Publish the independently reopened ABBO interval score stage."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity
from bijux_pollenomics_dev.ci.report_rebuild.qualified_sources import _regular_path
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_scale_epochs import (
    ARCHIVED_INTERVAL_ACTOR,
    ARCHIVED_SHA256,
)

FAMILY = Path("docs/report/pollen-reconstruction/age-interval-sensitivity")
PARENT = Path("docs/report/pollen-reconstruction/swedish-direct-pollen")
REPLAY = FAMILY / "replay.py"
DIRECT = Path(
    "packages/bijux-pollenomics-dev/src/"
    "bijux_pollenomics_dev/source_completion/swedish_direct_pollen.py"
)
SOURCE_INPUTS = (
    Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-004.json"),
    Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"),
    Path(
        "docs/report/source-relations/neotoma/legacyage-chronology/sample-depth-join.csv"
    ),
    ARCHIVED_INTERVAL_ACTOR,
    *(FAMILY.parent / name for name in sorted(ARCHIVED_SHA256)),
)
EPOCH_READERS = (
    DIRECT.with_name("swedish_owner_roster.py"),
    DIRECT.with_name("swedish_site_identity.py"),
    DIRECT.parent / "pollen_reconstruction/swedish_score_review.py",
    DIRECT.parent / "pollen_reconstruction/swedish_scale.py",
    DIRECT.parent / "pollen_reconstruction/swedish_scale_epochs.py",
    DIRECT.parent / "publication/json_outputs.py",
)
PREPARED = (
    "age-bin-support.csv",
    "input-manifest.json",
    "prepared/dataset-19913.json",
    "prepared/dataset-53995.json",
    "prepared/dataset-54001.json",
)
PRODUCTS = (
    "comparison.json",
    "predictions-scored.csv",
    "predictions/site-13338.json",
    "predictions/site-28869.json",
    "predictions/site-28872.json",
    "scores.csv",
    "summary.json",
)
TARGETS = {"19913": "13338", "53995": "28869", "54001": "28872"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run(
    repository: Path,
    stage: Path,
    stage_name: str,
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
        str(repository / REPLAY),
        stage_name,
        "--repository",
        str(repository),
        "--output",
        str(stage),
    ]
    if target is not None:
        if manifest_sha256 is None:
            raise ValueError("Swedish interval prediction lacks its preparation pin")
        argv += [
            "--target-dataset-id",
            target,
            "--expected-manifest-sha256",
            manifest_sha256,
        ]
    print(
        json.dumps(
            {"original_stage": stage_name, "target_dataset_id": target, "argv": argv}
        ),
        flush=True,
    )
    subprocess.run(argv, cwd=repository, env=env, check=True, timeout=600)


def _files(stage: Path) -> dict[str, Path]:
    if not stage.is_dir() or stage.is_symlink() or stage.resolve() != stage:
        raise ValueError("ABBO source stage must be a real directory")
    files: dict[str, Path] = {}
    directories: set[str] = set()
    for path in stage.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("ABBO stage contains an unsafe path")
        if path.is_file():
            files[path.relative_to(stage).as_posix()] = path
        else:
            directories.add(path.relative_to(stage).as_posix())
    if set(files) != set(PREPARED) | set(PRODUCTS) or directories != {
        "prepared",
        "predictions",
    }:
        raise ValueError("ABBO original stage file population differs")
    return files


def run(repository: Path, output: Path) -> dict[str, Any]:
    """Reopen the fixed current ABBO comparison before exporting its seven products."""
    repository = _regular_path(repository, directory=True)
    destination = require_absent_artifact_output(repository, output)
    if (
        destination.parent.name != "producer-output"
        or destination.name != "source-products"
    ):
        raise ValueError("ABBO result route differs")
    stage = destination.parent.parent / "retained-work"
    if stage.exists() or stage.is_symlink():
        raise ValueError("ABBO complete stage destination already exists")
    identities = {
        path.as_posix(): _regular_path(repository / path)
        for path in (*SOURCE_INPUTS, REPLAY, DIRECT, *EPOCH_READERS)
    }
    before = producer_input_identity(identities, repository)
    _run(repository, stage, "prepare")
    manifest_sha256 = _sha(_regular_path(stage / "input-manifest.json"))
    for target in TARGETS:
        _run(repository, stage, "predict", target, manifest_sha256)
    frozen = {
        site_id: _sha(_regular_path(stage / f"predictions/site-{site_id}.json"))
        for site_id in TARGETS.values()
    }
    _run(repository, stage, "score")
    files = _files(stage)
    if frozen != {
        site_id: _sha(files[f"predictions/site-{site_id}.json"])
        for site_id in TARGETS.values()
    }:
        raise ValueError("ABBO prediction changed after scoring")
    if producer_input_identity(identities, repository) != before:
        raise ValueError("ABBO source or original comparison changed during source run")
    frozen_results = {name: _sha(path) for name, path in files.items()}
    _run(repository, stage, "verify")
    if {name: _sha(path) for name, path in _files(stage).items()} != frozen_results:
        raise ValueError("ABBO stage changed during independent reopening")
    if producer_input_identity(identities, repository) != before:
        raise ValueError("ABBO source changed during independent reopening")
    destination.mkdir()
    for relative in PRODUCTS:
        product_path = destination / relative
        product_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(files[relative], product_path)
        if _sha(product_path) != _sha(files[relative]):
            raise ValueError("ABBO source output copy differs")
    result = {
        "schema_version": "abbo-age-interval-source-consumer.v2",
        "source_identity": before,
        "complete_stage_sha256": {
            relative: _sha(path) for relative, path in sorted(files.items())
        },
        "result_sha256": {
            relative: _sha(destination / relative) for relative in PRODUCTS
        },
        "frozen_prediction_sha256": frozen,
        "scope": "Prior-exposed ABBO comparison on a common training-pair scale, with a separately verified historical comparison.",
    }
    print(json.dumps(result, sort_keys=True), flush=True)
    return result


def main() -> None:
    """Run and independently reopen the ABBO comparison from a source-only CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.repository, args.output)


if __name__ == "__main__":
    main()
