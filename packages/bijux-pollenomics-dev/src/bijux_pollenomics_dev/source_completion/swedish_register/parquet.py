"""Write the source-keyed Swedish register as a confined Parquet artifact."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from .artifacts import new_artifact
from .model import SwedishSourceRegister, register_records

LEGACY_SCHEMA = pa.schema(
    [
        pa.field("entity_kind", pa.string(), nullable=False),
        pa.field("source_partition", pa.string(), nullable=False),
        pa.field("site_id", pa.string(), nullable=False),
        pa.field("source_site_id", pa.int64(), nullable=False),
        pa.field("collection_unit_id", pa.string()),
        pa.field("dataset_id", pa.string()),
        pa.field("sample_id", pa.string()),
        pa.field("country_code", pa.string(), nullable=False),
        pa.field("query_member", pa.bool_(), nullable=False),
        pa.field("source_name", pa.string()),
        pa.field("source_geopolitical", pa.list_(pa.string())),
        pa.field("country_decision_method", pa.string()),
        pa.field("country_decision_status", pa.string()),
        pa.field("country_ambiguity_reason", pa.string()),
        pa.field("boundary_version", pa.string()),
        pa.field("screen_status", pa.string()),
        pa.field("lra_admission_status", pa.string()),
        pa.field("reason_codes", pa.list_(pa.string())),
        pa.field("owned_comparable_age_claim_ids", pa.list_(pa.string())),
    ]
)

SCHEMA = (
    LEGACY_SCHEMA.append(pa.field("source_label_sweden", pa.bool_(), nullable=False))
    .append(pa.field("physical_group_id", pa.string()))
    .append(pa.field("physical_group_status", pa.string(), nullable=False))
    .append(pa.field("source_owner_disposition", pa.string()))
    .append(pa.field("current_lra_admission_status", pa.string()))
)


def write_register(
    register: SwedishSourceRegister,
    *,
    repository: Path,
    output: Path,
    source_snapshot: str,
    relational_manifest_sha256: str,
    screen_sha256: str,
    query_sha256: str,
    query_captured_at: str,
    query_membership_sha256: str | None = None,
    availability_sha256: str | None = None,
    owner_evidence_status: str = "unverified",
    unresolved_inventory_occurrences: int = 0,
) -> None:
    """Write a new private artifact without implying source or rights validation.

    The caller supplies already-verified evidence identities and must retain the
    corresponding source inputs. Existing artifacts are never overwritten.
    """
    for value in (relational_manifest_sha256, screen_sha256, query_sha256):
        if re.fullmatch(r"[a-f0-9]{64}", value) is None:
            raise ValueError("Source digests must be lowercase SHA-256 values")
    for optional_digest in (query_membership_sha256, availability_sha256):
        if (
            optional_digest is not None
            and re.fullmatch(r"[a-f0-9]{64}", optional_digest) is None
        ):
            raise ValueError("Source digests must be lowercase SHA-256 values")
    if (
        type(unresolved_inventory_occurrences) is not int
        or unresolved_inventory_occurrences < 0
    ):
        raise ValueError("Unresolved inventory occurrences must be nonnegative")
    if not source_snapshot or not query_captured_at:
        raise ValueError("Source snapshot and query capture time are required")
    metadata = {
        "schema_version": "swedish-source-register.v2",
        "source_partition": "neotoma",
        "source_snapshot": source_snapshot,
        "relational_manifest_sha256": relational_manifest_sha256,
        "screen_sha256": screen_sha256,
        "query_sha256": query_sha256,
        "query_captured_at": query_captured_at,
        "query_membership_sha256": query_membership_sha256,
        "availability_sha256": availability_sha256,
        "owner_evidence_status": owner_evidence_status,
        "unresolved_inventory_occurrences": unresolved_inventory_occurrences,
        "physical_group_policy": "unresolved.v1",
        "scope": "Source identities and historical screen outcomes; owner disposition is separate from physical-site identity and LRA readiness.",
    }
    schema = SCHEMA.with_metadata(
        {b"bijux.source_register": json.dumps(metadata, sort_keys=True).encode()}
    )
    table = pa.Table.from_pylist(register_records(register), schema=schema)
    with new_artifact(repository, output, ".parquet") as handle:
        pq.write_table(table, handle, compression="zstd")
