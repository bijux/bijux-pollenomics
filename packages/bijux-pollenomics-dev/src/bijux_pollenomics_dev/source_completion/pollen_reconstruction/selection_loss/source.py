"""Reopen the registered source, native endpoint and national request owners."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import csv
from dataclasses import dataclass
from hashlib import sha256
import io
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ...swedish_register.coverage import coverage
from ...swedish_source_use.neotoma_json import decode_neotoma_source
from ..national_execution.release_products import read_release
from ..national_execution.source_preparation import SourceSettings
from ..observed_profiles.chronology_access import collect_profile_inputs
from ..observed_profiles.endpoints import review_endpoints
from ..observed_profiles.historical_policy import classify_occurrences, read_policy
from ..observed_profiles.profiles import build_profiles

LOOKUP = Path(
    "docs/report/source-relations/neotoma/author-taxonomy-candidates/report.json"
)
LOOKUP_SHA256 = "5727ed9f735436aa6c806368be0bf1f39402c4f84575cb94562e8c879b6bb057"


@dataclass(frozen=True)
class Inputs:
    """Existing scoped source settings and independently pinned private peers."""

    sources: SourceSettings
    national_release: Path
    national_manifest_sha256: str
    depositional_review: Path
    depositional_manifest_sha256: str
    reviewer_records: Sequence[DecisionRecord] = ()
    reviewer_context: Mapping[str, str] | None = None
    verify_reviewer: DecisionVerifier | None = None


@dataclass(frozen=True)
class Evidence:
    """Validated source rows and precise outcome owners for the fixed source frame."""

    register: list[dict[str, Any]]
    profiles: list[dict[str, Any]]
    pairs: list[dict[str, Any]]
    endpoint_status: list[dict[str, Any]]
    contexts: list[dict[str, str]]
    requests: list[dict[str, Any]]
    identity: dict[str, Any]


def _pinned(path: Path, expected: str, max_bytes: int) -> bytes:
    body = read_regular_file(path, max_bytes=max_bytes)
    if sha256(body).hexdigest() != expected:
        raise ValueError(f"Selection source differs from its trusted pin: {path.name}")
    return body


def _depositional(inputs: Inputs) -> list[dict[str, str]]:
    directory = inputs.depositional_review
    original = decode_neotoma_source(
        _pinned(
            directory / "manifest.json",
            inputs.depositional_manifest_sha256,
            2 * 1024 * 1024,
        )
    )
    if (
        original["schema_version"] != "swedish-depositional-context.v1"
        or original["register_sha256"] != inputs.sources.register_sha256
        or original["rights"]
        != "private_source_review_only; redistribution_not_established"
    ):
        raise ValueError(
            "Depositional context does not bind this private source register"
        )
    body = _pinned(
        directory / "basin-roles.csv",
        original["product_sha256"]["basin-roles.csv"],
        16 * 1024 * 1024,
    )
    rows = list(csv.DictReader(io.StringIO(body.decode(), newline="")))
    if len(rows) != original["role_rows"]:
        raise ValueError("Depositional context source population differs")
    return [row for row in rows if row["source_partition"] == "neotoma"]


def _national(inputs: Inputs) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    directory = inputs.national_release
    head = _pinned(
        directory / "manifest.json", inputs.national_manifest_sha256, 16 * 1024 * 1024
    )
    manifest = decode_neotoma_source(head)
    if manifest["register_sha256"] != inputs.sources.register_sha256:
        raise ValueError("National request plan does not bind this source register")
    verified = read_release(
        directory,
        trusted_manifest_sha256=inputs.national_manifest_sha256,
        require_complete=False,
    )
    paths = manifest["product_sha256"]
    body = _pinned(
        directory / "work-plan.parquet", paths["work-plan.parquet"], 64 * 1024 * 1024
    )
    table = pq.read_table(pa.BufferReader(body))
    if table.num_rows != verified["request_rows"]:
        raise ValueError("National request population differs after ordinary readback")
    rows: list[dict[str, Any]] = table.to_pylist()
    return rows, manifest


def read(repository: Path, inputs: Inputs) -> Evidence:
    """Reassess source uses before tracing current metadata and historical endpoint roles."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    src = inputs.sources
    register_body = _pinned(src.register, src.register_sha256, 16 * 1024 * 1024)
    register = pq.read_table(pa.BufferReader(register_body))
    coverage(register)
    requests, national_manifest = _national(inputs)
    contexts = _depositional(inputs)
    counts, age_access = collect_profile_inputs(
        src.raw_root,
        src.normalized_root,
        src.register,
        src.register_sha256,
        src.retained_screen,
        policy=src.policy,
        capture_receipt=src.capture_receipt,
        trusted_capture_sha256=src.trusted_capture_sha256,
        public_responses=src.public_responses,
        historical_records=src.historical_records,
        reviewer_records=inputs.reviewer_records,
        reviewer_context=inputs.reviewer_context,
        verify_reviewer=inputs.verify_reviewer,
    )
    if counts["source_snapshot_id"] != national_manifest["source_snapshot"]:
        raise ValueError(
            "The refreshed source and retained national plan have different editions"
        )
    targets, lookup_bytes = read_policy(
        repository / LOOKUP, LOOKUP_SHA256, counts["source_snapshot_id"]
    )
    historical = review_endpoints(
        counts,
        classify_occurrences(counts, targets),
        age_access["ages"],
        age_access["refusals"],
    )
    profiles = build_profiles(counts)
    return Evidence(
        register.to_pylist(),
        profiles["sites"],
        historical["pairs"],
        historical["sites"],
        contexts,
        requests,
        {
            "source_snapshot_id": counts["source_snapshot_id"],
            "register_sha256": src.register_sha256,
            "retained_preliminary_screen_sha256": counts["retained_screen_sha256"],
            "depositional_review_manifest_sha256": inputs.depositional_manifest_sha256,
            "national_manifest_sha256": inputs.national_manifest_sha256,
            "historical_lookup_sha256": sha256(lookup_bytes).hexdigest(),
            "source_scope": "Private observed-profile and historical-source-point review. Depositional contexts are source labels only.",
            "count_and_metadata_authority": counts["source_use"],
            "historical_endpoint_authority": {
                key: value for key, value in age_access.items() if key != "ages"
            },
        },
    )
