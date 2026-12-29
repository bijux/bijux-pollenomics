"""Publish and independently verify the private Swedish selection-loss report."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import BoundedInputTree, OwnedTreeWriter
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)

from ...swedish_source_use.neotoma_json import native_json_text
from ..national_execution.source_preparation import SourceSettings
from .cohort import derive
from .products import figure, table
from .source import Inputs, read

_SCHEMA = "swedish-source-selection-loss.v1"
_LIMIT = 48 * 1024 * 1024


def _revision(repository: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()


def _products(repository: Path, inputs: Inputs) -> dict[str, bytes]:
    revision = _revision(repository)
    review = derive(read(repository, inputs))
    if _revision(repository) != revision:
        raise ValueError("Selection review checkout changed during replay")
    products = {
        "selection-loss.csv": table(review.rows),
        "attrition-map.svg": figure(review.rows),
        "source-site-evidence.json": (native_json_text(review.details) + "\n").encode(),
    }
    manifest = {
        "schema": _SCHEMA,
        "repository_revision": revision,
        "stratum_stage_rows": len(review.rows),
        "source_site_count": len(review.details["source_site_evidence"]),
        "scope": "private_registered_source_attrition;no_scientific_admission_or_land_area_inference",
        "product_sha256": {
            name: hashlib.sha256(raw).hexdigest() for name, raw in products.items()
        },
    }
    products["manifest.json"] = (native_json_text(manifest) + "\n").encode()
    return products


def publish(repository: Path, output: Path, inputs: Inputs) -> None:
    """Write new private review peers after current authority and ownership checks."""
    root = repository.resolve(strict=True)
    directory = require_absent_artifact_output(root, output)
    parent = directory.parent.stat(follow_symlinks=False)
    products = _products(root, inputs)
    if sum(map(len, products.values())) > _LIMIT:
        raise ValueError("The source-selection review exceeds its publication budget")
    with OwnedTreeWriter(
        directory,
        max_bytes=_LIMIT,
        max_files=len(products),
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        for name, raw in products.items():
            writer.write_bytes(name, raw)
        writer.validate_publication_attachment(directory)


def verify(repository: Path, directory: Path, inputs: Inputs) -> dict[str, Any]:
    """Repeat source-authority and stratum decisions before accepting saved peers."""
    expected = _products(repository.resolve(strict=True), inputs)
    with BoundedInputTree(directory, max_bytes=_LIMIT, max_files=len(expected)) as tree:
        if set(tree.directories) != {""} or tree.files.keys() != expected.keys():
            raise ValueError("Selection-review bundle inventory differs")
        for name, raw in expected.items():
            if tree.read(directory / name) != raw:
                raise ValueError(
                    f"Selection-review peer differs from independent source replay: {name}"
                )
        tree.validate()
    manifest: dict[str, Any] = json.loads(expected["manifest.json"])
    return manifest


def main() -> None:
    """Publish or independently reopen the fixed-frame selection analysis."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "verify"))
    for name in (
        "repository",
        "bundle",
        "raw-root",
        "normalized-root",
        "register",
        "retained-screen",
        "policy",
        "capture-receipt",
        "public-responses",
        "national-release",
        "depositional-review",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in (
        "register-sha256",
        "trusted-capture-sha256",
        "national-manifest-sha256",
        "depositional-manifest-sha256",
    ):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--historical-records", type=Path)
    args = parser.parse_args()
    settings = SourceSettings(
        args.raw_root,
        args.normalized_root,
        args.register,
        args.register_sha256,
        args.retained_screen,
        args.policy,
        args.capture_receipt,
        args.trusted_capture_sha256,
        args.public_responses,
        args.historical_records,
    )
    inputs = Inputs(
        settings,
        args.national_release,
        args.national_manifest_sha256,
        args.depositional_review,
        args.depositional_manifest_sha256,
    )
    if args.action == "publish":
        publish(args.repository, args.bundle, inputs)
    else:
        print(native_json_text(verify(args.repository, args.bundle, inputs)))


if __name__ == "__main__":
    main()
