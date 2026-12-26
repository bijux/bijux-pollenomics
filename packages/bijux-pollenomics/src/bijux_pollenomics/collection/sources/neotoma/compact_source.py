"""Bind compact Neotoma site summaries to their existing source authority."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import TYPE_CHECKING

from bijux_pollenomics.core.filesystem import read_regular_file

from .client import decode_neotoma_json_object, neotoma_download_dataset_id
from .production import load_validated_neotoma_raw_archive
from .site_inventory import (
    build_neotoma_site_rows_from_downloads,
    build_neotoma_site_snapshot_rows,
)
from .source_ownership.receipt import capture_marked_archive_dispositions

if TYPE_CHECKING:
    from bijux_pollenomics.analysis.lra.materialization.models import SourceRow
    from bijux_pollenomics.analysis.lra.materialization.reading import NeotomaEvidence

COMPACT_SOURCE_SCHEMA = "neotoma-compact-source-authority.v1"
COMPACT_INVENTORY_SCHEMA = "neotoma-compact-site-inventory.v1"


def compact_source_binding(snapshot: str) -> dict[str, object]:
    """Describe the source epoch without asserting acquisition or scientific admission."""
    return {
        "schema_version": COMPACT_SOURCE_SCHEMA,
        "source_snapshot_id": snapshot,
        "claims_not_made": [
            "original_acquisition_custody",
            "source_rights",
            "scientific_admission",
        ],
    }


def validate_compact_source(
    compact_path: Path, raw_root: Path, *, expected_content: bytes | None = None
) -> str:
    """Replay the exact compact inventory against accepted, verified owners."""
    content = read_regular_file(compact_path, max_bytes=512 * 1024 * 1024)
    if expected_content is not None and content != expected_content:
        raise ValueError("Neotoma compact inventory changed before source validation")
    payload = decode_neotoma_json_object(content)
    if payload.get("schema_version") != COMPACT_INVENTORY_SCHEMA:
        raise ValueError("Neotoma compact inventory schema is unavailable")
    binding = payload.get("source_authority")
    if (
        not isinstance(binding, dict)
        or binding.get("schema_version") != COMPACT_SOURCE_SCHEMA
    ):
        raise ValueError("Neotoma compact source authority is unavailable")
    rows, snapshot = load_validated_neotoma_raw_archive(raw_root)
    if binding != compact_source_binding(snapshot):
        raise ValueError("Neotoma compact source epoch or scope differs")
    receipt, _ = capture_marked_archive_dispositions(raw_root, rows)
    if (
        receipt is None
        or receipt.get("schema_version") != "neotoma-request-bound-dispositions.v2"
    ):
        raise ValueError("Neotoma compact source owner receipt is unavailable")
    accepted = {
        item["dataset_id"]
        for item in receipt["dispositions"]
        if item.get("status") == "accepted"
    }
    accepted_rows = [
        row
        for row in rows
        if neotoma_download_dataset_id(row, clean_optional_text_fn=str) in accepted
    ]
    expected = build_neotoma_site_snapshot_rows(
        build_neotoma_site_rows_from_downloads(accepted_rows)
    )
    if (
        json.dumps(payload.get("rows"), sort_keys=True, allow_nan=False)
        != json.dumps(expected, sort_keys=True, allow_nan=False)
        or type(payload.get("site_count")) is not int
        or payload.get("site_count") != len(expected)
        or type(payload.get("dataset_count")) is not int
        or payload.get("dataset_count") != len(accepted_rows)
    ):
        raise ValueError(
            "Neotoma compact inventory differs from accepted source owners"
        )
    _, rechecked_snapshot = load_validated_neotoma_raw_archive(raw_root)
    if rechecked_snapshot != snapshot:
        raise ValueError("Neotoma compact source changed during validation")
    if read_regular_file(compact_path, max_bytes=512 * 1024 * 1024) != content:
        raise ValueError("Neotoma compact inventory changed during source validation")
    return snapshot


@dataclass(frozen=True)
class CompactSourceEvidence:
    """Expose source-owner-matched rows without scientific admission."""

    evidence: NeotomaEvidence
    accepted_datasets: frozenset[str]
    compact_path: Path
    compact_sha256: str

    def assert_unchanged(self) -> None:
        content = read_regular_file(self.compact_path, max_bytes=512 * 1024 * 1024)
        if sha256(content).hexdigest() != self.compact_sha256:
            raise ValueError("Neotoma compact inventory changed during source access")
        self.evidence.assert_unchanged()

    def rows(self, surface: str) -> Iterator[SourceRow]:
        if surface not in {"datasets", "samples", "observations"}:
            raise ValueError("Unsupported compact source detail surface")
        self.assert_unchanged()
        for row in self.evidence.rows(surface):
            if row.payload().get("dataset_id") in self.accepted_datasets:
                yield row
        self.assert_unchanged()


def read_compact_source_evidence(
    compact_path: Path, raw_root: Path, relational_root: Path
) -> CompactSourceEvidence:
    """Resolve source-owned detail without copying it into the compact inventory."""
    from bijux_pollenomics.analysis.lra.materialization.reading import (
        read_neotoma_evidence,
    )

    from .lineage_owner import lineage_owner_scope

    compact_bytes = read_regular_file(compact_path, max_bytes=512 * 1024 * 1024)
    snapshot = validate_compact_source(
        compact_path, raw_root, expected_content=compact_bytes
    )
    scope = lineage_owner_scope(raw_root, relational_root)
    evidence = read_neotoma_evidence(raw_root, relational_root)
    if (
        scope.source_snapshot_id != snapshot
        or evidence.manifest().get("source_snapshot_id") != snapshot
    ):
        raise ValueError("Neotoma compact and relational source epochs differ")
    result = CompactSourceEvidence(
        evidence,
        scope.accepted_datasets,
        compact_path,
        sha256(compact_bytes).hexdigest(),
    )
    result.assert_unchanged()
    return result
