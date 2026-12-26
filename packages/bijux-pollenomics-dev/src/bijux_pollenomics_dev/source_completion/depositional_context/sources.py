"""Bind context projections to accepted source readers and identified products."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_custody import SourceRow, checked_directory

from .publication import publication_roles
from .roles import ContextRole, checked_roles, context_role


def neotoma_roles(
    register: list[dict[str, Any]], sources: Iterable[SourceRow]
) -> tuple[ContextRole, ...]:
    """Preserve every selected unit, checking its exact site owner."""
    selected = [row for row in register if row["entity_kind"] == "collection_unit"]
    owners = {row["collection_unit_id"]: row for row in selected}
    if len(owners) != len(selected):
        raise ValueError("Register collection unit identity repeats")
    samples = [row for row in register if row["entity_kind"] == "sample"]
    if len({row["sample_id"] for row in samples}) != len(samples) or any(
        row["collection_unit_id"] not in owners
        or row["site_id"] != owners[row["collection_unit_id"]]["site_id"]
        for row in samples
    ):
        raise ValueError("Registered sample context ownership is invalid")
    counts = Counter(row["collection_unit_id"] for row in samples)
    output = []
    seen = set()
    for source in sources:
        row = source.payload()
        identifier = row["collection_unit_id"]
        if identifier not in owners:
            continue
        if identifier in seen or row["site_id"] != owners[identifier]["site_id"]:
            raise ValueError("Context collection unit owner changed or repeats")
        seen.add(identifier)
        output.append(
            context_role(
                partition="neotoma",
                record_id=identifier,
                site_id=row["site_id"],
                locator=json.dumps(source.locator(), sort_keys=True),
                literal=row["source_payload"].get("depositionalenvironment"),
                country_status=owners[identifier]["country_decision_status"]
                or "unresolved",
                registered_sample_rows=counts[identifier],
            )
        )
    if seen != set(owners):
        raise ValueError("Register context source units are missing")
    return checked_roles(output)


def read_bridge(
    directory: Path, manifest_sha256: str
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read the verified publication bridge, keeping metadata claims qualified."""
    directory = checked_directory(directory)
    manifest_raw = read_regular_file(directory / "manifest.json", max_bytes=2_000_000)
    if hashlib.sha256(manifest_raw).hexdigest() != manifest_sha256:
        raise ValueError("Publication bridge manifest identity differs")
    manifest = json.loads(manifest_raw)
    if manifest["schema_version"] != "swedish-publication-bridge.v1":
        raise ValueError("Publication bridge schema differs")
    raw = read_regular_file(
        directory / "sequence-grid-bridge.csv", max_bytes=32_000_000
    )
    if (
        hashlib.sha256(raw).hexdigest()
        != manifest["product_sha256"]["sequence-grid-bridge.csv"]
    ):
        raise ValueError("Publication bridge rows differ from the manifest")
    rows: list[dict[str, Any]] = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    for row in rows:
        for key in ("native_cells", "native_header_cells"):
            row[key] = json.loads(row[key])
    if len(rows) != manifest["native_source_rows"]:
        raise ValueError("Publication bridge source row count differs")
    return rows, manifest


def collect(
    *,
    repository: Path,
    register: Path,
    register_sha256: str,
    publication_bridge: Path,
    bridge_manifest_sha256: str,
) -> dict[str, Any]:
    """Project context evidence without authenticating physical basin histories."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    from ..swedish_register.coverage import coverage

    repository = checked_directory(repository)
    register = checked_directory(register.parent) / register.name
    register_raw = read_regular_file(register, max_bytes=16_000_000)
    if hashlib.sha256(register_raw).hexdigest() != register_sha256:
        raise ValueError("Source register identity differs")
    table = pq.read_table(pa.BufferReader(register_raw))
    register_support = coverage(table)
    evidence = read_neotoma_evidence(
        repository / "data/neotoma/raw/neotoma_pollen_dataset_downloads",
        repository / "data/neotoma/relational",
    )
    if (
        hashlib.sha256(evidence.manifest_bytes).hexdigest()
        != register_support["provenance"]["relational_manifest_sha256"]
    ):
        raise ValueError("Register and context source editions differ")
    bridge, bridge_metadata = read_bridge(publication_bridge, bridge_manifest_sha256)
    roles = checked_roles(
        [
            *neotoma_roles(table.to_pylist(), evidence.rows("collection_units")),
            *publication_roles(bridge),
        ]
    )
    evidence.assert_unchanged()
    if read_regular_file(register, max_bytes=16_000_000) != register_raw:
        raise ValueError("Source register changed during context projection")
    if read_bridge(publication_bridge, bridge_manifest_sha256)[0] != bridge:
        raise ValueError("Publication context source changed during projection")
    return {
        "roles": [row.payload() for row in roles],
        "register_sha256": register_sha256,
        "register_support": register_support,
        "bridge_manifest_sha256": bridge_manifest_sha256,
        "bridge_source_revision": bridge_metadata["source_revision"],
        "source_owner_status": evidence.owner_evidence_status,
        "neotoma_inputs": evidence.input_records(),
        "scope": "Selected Neotoma units and Swedish publication metadata; edition rows and context cells are not independent basins or pollen observations.",
        "rights": "private_source_review_only; redistribution_not_established",
        "dated_context": "LandClim I source windows are retained; no independently qualified transitions, timeless receptor or model footprint is inferred.",
    }
