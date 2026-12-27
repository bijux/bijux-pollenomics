"""Reconcile a pinned private register to its identified relational source frame."""

from __future__ import annotations

import argparse
import hashlib
import inspect
import io
import json
from pathlib import Path
import subprocess
from typing import Any

import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.source_completion.swedish_register import capture, model
from bijux_pollenomics_dev.source_completion.swedish_register.coverage import coverage
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
    check,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.check import (
    expected_occurrences,
    verify_register,
)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _runtime_sources(root: Path) -> dict[str, bytes]:
    prefix = Path(
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_register"
    )
    modules = (
        (Path(__file__), prefix / "occurrence_ownership/audit.py"),
        (Path(check.__file__), prefix / "occurrence_ownership/check.py"),
        (Path(capture.__file__), prefix / "capture.py"),
        (Path(model.__file__), prefix / "model.py"),
    )
    if (
        expected_occurrences is not check.expected_occurrences
        or verify_register is not check.verify_register
        or inspect.getmodule(expected_occurrences) is not check
        or inspect.getmodule(verify_register) is not check
        or inspect.getmodule(capture._surface) is not capture
        or inspect.getmodule(capture.capture) is not capture
        or vars(capture)["expected_occurrences"] is not expected_occurrences
        or vars(capture)["verify_register"] is not verify_register
        or vars(capture)["reconcile_register"] is not model.reconcile_register
        or vars(capture)["register_records"] is not model.register_records
    ):
        raise ValueError("Imported checker or producer callable owner differs")
    result: dict[str, bytes] = {}
    for loaded, relative in modules:
        expected = root / relative
        if loaded.resolve(strict=True) != expected.resolve(strict=True):
            raise ValueError("Loaded source owner differs from selected checkout")
        result[str(relative)] = read_regular_file(expected, max_bytes=4 * 1024 * 1024)
    return result


def audit(
    source_root: Path, query: Path, register: Path, register_sha256: str
) -> dict[str, Any]:
    """Audit exact source bytes and output rows without treating geography as truth."""
    root = source_root.resolve(strict=True)
    query_raw = read_regular_file(query, max_bytes=32 * 1024 * 1024)
    register_raw = read_regular_file(register, max_bytes=128 * 1024 * 1024)
    if _sha(register_raw) != register_sha256:
        raise ValueError("Register differs from its declared identity")
    query_doc = json.loads(query_raw)
    declaration, _ = capture._read_object(root / capture.QUERY_DECLARATION)
    declared = [x for x in declaration["sources"] if x["file"] == capture.QUERY_NAME]
    if (
        len(declared) != 1
        or declared[0]["sha256"] != _sha(query_raw)
        or query_doc.get("status") != "success"
    ):
        raise ValueError("Query differs from the declared source")
    query_entries = query_doc["data"]
    query_occurrence_ids = [row["site"]["siteid"] for row in query_entries]
    if any(type(value) is not int or value <= 0 for value in query_occurrence_ids):
        raise ValueError("Query source occurrence has an invalid native site identity")
    query_ids = set(query_occurrence_ids)
    evidence = read_neotoma_evidence(root / capture.RAW, root / capture.RELATIONAL)
    manifest = evidence.manifest()
    manifest_sha = _sha(evidence.manifest_bytes)
    screen_raw = read_regular_file(root / capture.SCREEN, max_bytes=32 * 1024 * 1024)
    availability_raw = read_regular_file(
        root / capture.AVAILABILITY, max_bytes=32 * 1024 * 1024
    )
    table = pq.read_table(io.BytesIO(register_raw))
    coverage(table)
    metadata = json.loads((table.schema.metadata or {})[b"bijux.source_register"])
    if (
        metadata.get("schema_version") != "swedish-source-register.v2"
        or metadata.get("query_sha256") != _sha(query_raw)
        or metadata.get("relational_manifest_sha256") != manifest_sha
        or metadata.get("source_snapshot") != manifest["source_snapshot_id"]
        or declaration.get("relational_manifest_sha256") != manifest_sha
        or metadata.get("screen_sha256") != _sha(screen_raw)
        or metadata.get("availability_sha256") != _sha(availability_raw)
        or metadata.get("owner_evidence_status") != evidence.owner_evidence_status
        or metadata.get("query_membership_sha256")
        != _sha(("\n".join(map(str, sorted(query_ids))) + "\n").encode())
    ):
        raise ValueError("Register and source identities differ")
    surfaces = {
        kind: capture._surface(root, manifest, name)
        for kind, name in (
            ("site", "sites"),
            ("collection_unit", "collection_units"),
            ("dataset", "datasets"),
            ("sample", "samples"),
        )
    }
    roster = expected_occurrences(surfaces, query_ids)
    rows = table.to_pylist()
    owner_statuses = dict(evidence.selected_owner_statuses)
    if any(
        row["source_owner_disposition"]
        != owner_statuses.get(row["dataset_id"], "unverified")
        for row in rows
        if row["entity_kind"] in {"dataset", "sample"}
    ):
        raise ValueError("Register source-owner disposition differs from evidence")
    summary = verify_register(roster, rows)
    evidence.assert_unchanged()
    if (
        read_regular_file(query, max_bytes=32 * 1024 * 1024) != query_raw
        or read_regular_file(register, max_bytes=128 * 1024 * 1024) != register_raw
        or read_regular_file(root / capture.SCREEN, max_bytes=32 * 1024 * 1024)
        != screen_raw
        or read_regular_file(root / capture.AVAILABILITY, max_bytes=32 * 1024 * 1024)
        != availability_raw
    ):
        raise ValueError("Query or register changed during the audit")
    return {
        "schema_version": "swedish-source-occurrence-audit.v1",
        "source_snapshot": manifest["source_snapshot_id"],
        "relational_manifest_sha256": manifest_sha,
        "query_sha256": _sha(query_raw),
        "register_sha256": register_sha256,
        "raw_manifest_sha256": dict(evidence.raw_files)["manifest.json"],
        "selected_owner_files": dict(evidence.owner_files),
        "owner_evidence_status": evidence.owner_evidence_status,
        "summary": summary,
        "occurrences": roster,
        "query_occurrences": [
            {
                "source_index": index,
                "source_site_id": native_id,
                "source_row_canonical_sha256": _sha(
                    json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
                ),
            }
            for index, (row, native_id) in enumerate(
                zip(query_entries, query_occurrence_ids, strict=True)
            )
        ],
        "assumptions": {
            "source_completeness": "Frozen relational frame only; no claim that every Swedish source was found.",
            "country": "Recorded country and source labels are source/producer decisions, not independently validated locations.",
            "parser": "The manifest-bound relational surfaces and declared query grammar are the input roster; duplicate source keys are refused.",
            "physical_identity": "Source occurrences remain separate; no physical equivalence is inferred.",
            "source_use": "Private metadata-only source review; no public redistribution or scientific admission is granted by this audit.",
            "execution": "The repository revision identifies the checkout, not an independent attestation of execution or original acquisition.",
        },
    }


def publish(
    repository: Path,
    source_root: Path,
    query: Path,
    register: Path,
    register_sha256: str,
    output: Path,
) -> None:
    """Write a new private receipt after source and register identity checks."""
    root = repository.resolve(strict=True)
    destination = require_absent_artifact_output(root, output)
    parent = destination.parent.stat(follow_symlinks=False)
    runtime_sources = _runtime_sources(root)
    result = audit(source_root, query, register, register_sha256)
    result["repository_head"] = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    result["executing_source_sha256"] = {
        path: _sha(raw) for path, raw in runtime_sources.items()
    }
    if _runtime_sources(root) != runtime_sources:
        raise ValueError("Runtime source owners changed during the audit")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=len(raw),
        max_files=1,
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        writer.write_bytes("occurrences.json", raw)
        if _runtime_sources(root) != runtime_sources:
            raise ValueError("Runtime source owners changed during publication")
        writer.validate_publication_attachment(destination)


def main() -> None:
    """Read a source frame and publish a private, reversible occurrence receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repository", "source-root", "query", "register", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    args = parser.parse_args()
    publish(
        args.repository,
        args.source_root,
        args.query,
        args.register,
        args.register_sha256,
        args.output,
    )


if __name__ == "__main__":
    main()
