"""Produce private, source-bound Swedish use-review artifacts."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError

from .neotoma_public import materialize_public_observations
from .products import build_products
from .reconciliation import reconcile_public_counts
from .register import capture_use_matrix
from .requests import prepare_requests


def write_review_bundle(
    *,
    repository: Path,
    output: Path,
    raw_root: Path,
    normalized_root: Path,
    register: Path,
    register_sha256: str,
    policy: Path,
    capture: Path,
    capture_sha256: str,
    responses: Path,
    source_report: Path,
    source_report_sha256: str,
    metadata_manifest: Path,
    metadata_manifest_sha256: str,
    metadata_dir: Path,
    command: str,
) -> dict[str, Any]:
    """Write an absent private artifact bundle only after validating its inputs."""
    root = repository.resolve(strict=True)
    destination = output if output.is_absolute() else root / output
    try:
        destination = require_absent_artifact_output(root, destination)
    except ReportRebuildError as error:
        raise ValueError(
            "An absent output under repository artifacts is required"
        ) from error
    parent = destination.parent.stat(follow_symlinks=False)
    parent_identity = (parent.st_dev, parent.st_ino)
    receipt = read_regular_file(capture, max_bytes=32 * 1024 * 1024)
    if sha256(receipt).hexdigest() != capture_sha256:
        raise ValueError("Public capture differs from its trusted pin")
    entries = json.loads(receipt).get("results")
    if not isinstance(entries, list) or any(
        not isinstance(r, dict)
        or type(r.get("dataset_id")) is not int
        or r["dataset_id"] <= 0
        for r in entries
    ):
        raise ValueError("Public capture dataset roster is invalid")
    ids = tuple(r["dataset_id"] for r in entries)
    if len(set(ids)) != len(ids):
        raise ValueError("Public capture dataset identities are duplicated")
    content = {
        identity: read_regular_file(
            responses / f"{identity}.json", max_bytes=20 * 1024 * 1024
        )
        for identity in ids
        if (responses / f"{identity}.json").exists()
    }
    policy_bytes = read_regular_file(policy, max_bytes=4 * 1024 * 1024)
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    results, refusals = materialize_public_observations(
        evidence,
        ids,
        policy_bytes=policy_bytes,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=capture_sha256,
        public_responses=content,
    )
    matrix = reconcile_public_counts(
        capture_use_matrix(register, register_sha256), results
    )
    drafts = prepare_requests(
        source_report,
        source_report_sha256,
        metadata_manifest,
        metadata_manifest_sha256,
        {
            h: metadata_dir / f"pangaea-{h.lower()}-pollen-metadata.jsonld"
            for h in ("ADRAN", "GARASEL", "LEVEANIE")
        },
    )
    products = build_products(matrix, drafts)
    products["source-authorities.json"] = (
        json.dumps(
            {
                "authorities": {
                    str(i): [asdict(a) for a in r.authorities]
                    for i, r in results.items()
                },
                "refusals": refusals,
                "scope": "Analysis and internal count observations only; no scientific approval, coordinates or public release.",
            },
            sort_keys=True,
            indent=2,
        )
        + "\n"
    ).encode()
    export_receipt = json.loads(products["public-export-test.json"])
    export_receipt["generating_command"] = command
    products["public-export-test.json"] = (
        json.dumps(export_receipt, sort_keys=True, indent=2) + "\n"
    ).encode()
    revision = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    manifest = {
        "source_snapshot": matrix.summary["source_snapshot_id"],
        "register_sha256": matrix.register_sha256,
        "capture_sha256": capture_sha256,
        "policy_sha256": sha256(policy_bytes).hexdigest(),
        "repository_head": revision,
        "repository_head_scope": "Git HEAD only; not executing-code or clean-checkout attestation",
        "generating_command": command,
        "summary": matrix.summary,
        "refusals": refusals,
        "files": {
            name: sha256(data).hexdigest() for name, data in sorted(products.items())
        },
        "scope": "Private review; public status surfaces are synthetic controlled examples only.",
    }
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(len(data) for data in products.values()) + len(manifest_bytes),
        max_files=len(products) + 1,
        private=True,
        expected_parent=parent_identity,
    ) as writer:
        for name, data in products.items():
            writer.write_bytes(name, data)
        writer.write_bytes("manifest.json", manifest_bytes)
        writer.validate_attachment()
    return manifest


def main() -> None:
    """Build the confined source-use review bundle from identified inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    for option in (
        "repository",
        "output",
        "raw-root",
        "normalized-root",
        "register",
        "policy",
        "capture",
        "responses",
        "source-report",
        "metadata-manifest",
        "metadata-dir",
    ):
        parser.add_argument("--" + option, type=Path, required=True)
    for option in (
        "register-sha256",
        "capture-sha256",
        "source-report-sha256",
        "metadata-manifest-sha256",
    ):
        parser.add_argument("--" + option, required=True)
    values = vars(parser.parse_args())
    result = write_review_bundle(
        **values,
        command=shlex.join(
            [sys.executable, "-m", __package__ + ".delivery", *sys.argv[1:]]
        ),
    )
    print(
        json.dumps(
            {
                "datasets": result["summary"]["datasets"],
                "public_count_sources": result["summary"]["public_count_sources"],
                "refused_sources": len(result["refusals"]),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
