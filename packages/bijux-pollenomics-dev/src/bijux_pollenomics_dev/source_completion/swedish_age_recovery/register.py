"""Reconcile the source-qualified screen to the frozen Swedish register."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from importlib import import_module
import io
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from .source import CapturedRecoveryReview


@dataclass(frozen=True)
class RegisterBinding:
    """Register identity and the source-assigned versus broader query frame."""

    register_sha256: str
    total_registered_samples: int
    assigned_swedish_samples: int
    other_registered_samples: int


def _load_register(raw: bytes) -> Any:
    """Load the optional register dependency only for this producer."""
    from bijux_pollenomics_dev.source_completion.swedish_register.coverage import (
        coverage,
    )

    table = import_module("pyarrow.parquet").read_table(io.BytesIO(raw))
    coverage(table)
    return table


def bind_register(
    captured: CapturedRecoveryReview, path: Path, expected_sha256: str
) -> RegisterBinding:
    """Verify register custody and exact assigned sample membership/decisions.

    The broader register retains source-query members without an assigned Swedish
    country. They are reported separately and not treated as screened Swedish
    samples, independent basins, or LRA-admitted sites.
    """
    if len(expected_sha256) != 64 or any(
        c not in "0123456789abcdef" for c in expected_sha256
    ):
        raise ValueError("Register requires a lowercase SHA-256")
    raw = read_regular_file(path, max_bytes=128 * 1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Register differs from its expected identity")
    table = _load_register(raw)
    provenance = json.loads((table.schema.metadata or {})[b"bijux.source_register"])
    if (
        provenance.get("source_snapshot") != captured.source_snapshot_id
        or provenance.get("relational_manifest_sha256")
        != captured.normalized_manifest_sha256
        or provenance.get("screen_sha256") != captured.screen_sha256
        or provenance.get("owner_evidence_status") != captured.owner_evidence_status
        or provenance.get("unresolved_inventory_occurrences")
        != captured.unresolved_inventory_occurrences
    ):
        raise ValueError("Register provenance differs from screen source authority")
    rows = table.to_pylist()
    sites = {row["site_id"]: row for row in rows if row["entity_kind"] == "site"}
    if any(
        site_id not in sites or sites[site_id]["source_name"] != name
        for site_id, name in captured.site_names.items()
    ):
        raise ValueError("Register site name differs from source")
    registered = [row for row in rows if row["entity_kind"] == "sample"]
    assigned = {
        row["sample_id"]: row for row in registered if row["country_code"] == "SE"
    }
    screen = {row["sample_id"]: row for row in captured.assigned_screen}
    if (
        len(assigned) != sum(row["country_code"] == "SE" for row in registered)
        or len(screen) != len(captured.assigned_screen)
        or assigned.keys() != screen.keys()
    ):
        raise ValueError("Register and screen assigned Swedish sample rosters differ")
    fields = (
        "site_id",
        "collection_unit_id",
        "dataset_id",
        "country_code",
        "screen_status",
        "lra_admission_status",
        "reason_codes",
        "owned_comparable_age_claim_ids",
    )
    for sample_id, row in assigned.items():
        if any(row[field] != screen[sample_id].get(field) for field in fields):
            raise ValueError("Register sample screen or owner differs")
    if read_regular_file(path, max_bytes=128 * 1024 * 1024) != raw:
        raise ValueError("Register changed during source review")
    return RegisterBinding(
        expected_sha256, len(registered), len(assigned), len(registered) - len(assigned)
    )
