"""Publish, verify and trace the private Bussjösjön panel-eligibility review."""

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
from .coverage import Review, build
from .products import figure, parquet
from .source import Inputs

_SCHEMA = "bussjosjon-panel-eligibility.v1"
_LIMIT = 8 * 1024 * 1024


def _revision(repository: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()


def _products(repository: Path, inputs: Inputs) -> tuple[dict[str, bytes], Review]:
    revision = _revision(repository)
    review = build(repository, inputs)
    if _revision(repository) != revision:
        raise ValueError("Panel source checkout changed during replay")
    body = {
        "panel-eligibility.parquet": parquet(review),
        "missing-taxa.svg": figure(review.rows),
        "source-support.json": (native_json_text(review.support) + "\n").encode(),
    }
    manifest = {
        "schema": _SCHEMA,
        "repository_revision": revision,
        "products_sha256": {
            name: hashlib.sha256(raw).hexdigest() for name, raw in body.items()
        },
        "source_census": review.support["census"],
        "panel_window_records": len(review.rows),
        "scope": "private_source_support_for_conditional_models",
    }
    body["manifest.json"] = (native_json_text(manifest) + "\n").encode()
    return body, review


def publish(repository: Path, output: Path, inputs: Inputs) -> None:
    """Publish the verified source coverage and scientific refusals privately."""
    root = repository.resolve(strict=True)
    directory = require_absent_artifact_output(root, output)
    parent = directory.parent.stat(follow_symlinks=False)
    products, _ = _products(root, inputs)
    if sum(map(len, products.values())) > _LIMIT:
        raise ValueError(
            "Panel eligibility product family exceeds its publication budget"
        )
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


def _verified(
    repository: Path, directory: Path, inputs: Inputs
) -> tuple[dict[str, Any], Review]:
    root = repository.resolve(strict=True)
    expected, review = _products(root, inputs)
    with BoundedInputTree(directory, max_bytes=_LIMIT, max_files=len(expected)) as tree:
        if tree.files.keys() != expected.keys() or set(tree.directories) != {""}:
            raise ValueError("Panel eligibility publication inventory differs")
        for name, expected_bytes in expected.items():
            if tree.read(directory / name) != expected_bytes:
                raise ValueError(
                    f"Panel eligibility peer differs from independent source replay: {name}"
                )
        tree.validate()
    manifest: dict[str, Any] = json.loads(expected["manifest.json"])
    return manifest, review


def verify(repository: Path, directory: Path, inputs: Inputs) -> dict[str, Any]:
    """Reopen the original source authorities and require exact output peers."""
    manifest, _ = _verified(repository, directory, inputs)
    return manifest


def trace(
    repository: Path, directory: Path, inputs: Inputs, *, panel: str, window: str
) -> dict[str, Any]:
    """Return the verified window and its exact included or unavailable owners."""
    manifest, review = _verified(repository, directory, inputs)
    matching = [
        row
        for row in review.rows
        if (row["panel_id"], row["window_id"]) == (panel, window)
    ]
    if len(matching) != 1:
        raise ValueError("Panel and window must identify one retained support record")
    row = matching[0]
    owners = set(row["source_sample_ids"])
    return {
        "manifest": manifest,
        "row": row,
        "source_owners": [
            owner
            for owner in review.support["source_owners"]
            if owner["sample_id"] in owners
        ],
        "scope": review.support["scope"],
    }


def main() -> None:
    """Write, verify or inspect a privately qualified conditional panel audit."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "verify", "trace"))
    for name in (
        "repository",
        "bundle",
        "raw-root",
        "normalized-root",
        "policy",
        "capture",
        "response",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--trusted-capture-sha256", required=True)
    parser.add_argument("--panel")
    parser.add_argument("--window")
    args = parser.parse_args()
    inputs = Inputs(
        args.raw_root,
        args.normalized_root,
        args.policy,
        args.capture,
        args.trusted_capture_sha256,
        args.response,
    )
    if args.action == "publish":
        publish(args.repository, args.bundle, inputs)
    elif args.action == "verify":
        print(native_json_text(verify(args.repository, args.bundle, inputs)))
    else:
        if not args.panel or not args.window:
            parser.error("trace requires --panel and --window")
        print(
            native_json_text(
                trace(
                    args.repository,
                    args.bundle,
                    inputs,
                    panel=args.panel,
                    window=args.window,
                )
            )
        )


if __name__ == "__main__":
    main()
