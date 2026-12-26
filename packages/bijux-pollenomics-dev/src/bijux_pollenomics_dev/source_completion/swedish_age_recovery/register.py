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
    query_sha256: str
    query_membership_sha256: str
    availability_sha256: str
    query_captured_at: str


def _load_register(raw: bytes) -> Any:
    """Load the optional register dependency only for this producer."""
    from bijux_pollenomics_dev.source_completion.swedish_register.coverage import (
        coverage,
    )

    table = import_module("pyarrow.parquet").read_table(io.BytesIO(raw))
    coverage(table)
    return table


def _bind_source_roster(
    captured: CapturedRecoveryReview, rows: list[dict[str, Any]]
) -> None:
    """Check every selected site's native child membership, including unassigned rows.

    This checks the supplied register's selected sites, not whether its captured
    query is a complete source inventory. Query completeness remains governed by
    the register's own source capture and its independently supplied digest.
    """
    evidence = captured.source_evidence
    keys = {
        "site": "site_id",
        "collection_unit": "collection_unit_id",
        "dataset": "dataset_id",
        "sample": "sample_id",
    }
    source_surfaces = {
        "site": "sites",
        "collection_unit": "collection_units",
        "dataset": "datasets",
        "sample": "samples",
    }
    selected: dict[str, dict[str, dict[str, Any]]] = {}
    native: dict[str, dict[str, dict[str, Any]]] = {}
    for kind, key in keys.items():
        subset = [row for row in rows if row["entity_kind"] == kind]
        selected[kind] = {row[key]: row for row in subset}
        if len(selected[kind]) != len(subset):
            raise ValueError("Register source identity repeats")
        source_rows = [
            source.payload() for source in evidence.rows(source_surfaces[kind])
        ]
        native[kind] = {row[key]: row for row in source_rows}
        if len(native[kind]) != len(source_rows):
            raise ValueError("Native source identity repeats")
    site_ids = set(selected["site"])
    if not site_ids <= native["site"].keys():
        raise ValueError("Register site is absent from source")
    for site_id, row in selected["site"].items():
        actual = native["site"][site_id]
        payload = actual.get("source_payload")
        if (
            not isinstance(payload, dict)
            or row.get("source_name") != payload.get("sitename")
            or any(
                row.get(field) != actual.get(field)
                for field in (
                    "source_site_id",
                    "country_code",
                    "source_geopolitical",
                    "country_decision_method",
                    "country_decision_status",
                    "country_ambiguity_reason",
                    "boundary_version",
                )
            )
        ):
            raise ValueError("Register site differs from source owner")
    for kind in keys:
        if kind == "site":
            continue
        expected = {
            identity: row
            for identity, row in native[kind].items()
            if row.get("site_id") in site_ids
        }
        if expected.keys() != selected[kind].keys():
            raise ValueError(f"Register {kind} source roster differs")
        fields = {
            "collection_unit": ("site_id", "country_code"),
            "dataset": ("site_id", "collection_unit_id", "country_code"),
            "sample": ("site_id", "collection_unit_id", "dataset_id", "country_code"),
        }[kind]
        for identity, row in selected[kind].items():
            if any(row.get(field) != expected[identity].get(field) for field in fields):
                raise ValueError(f"Register {kind} source owner differs")
            if kind in {"dataset", "sample"}:
                expected_owner = dict(evidence.selected_owner_statuses).get(
                    row["dataset_id"], "unverified"
                )
                if row.get("source_owner_disposition") != expected_owner:
                    raise ValueError("Register dataset owner disposition differs")
    screen = {row["sample_id"]: row for row in captured.source_screen}
    for sample_id, row in selected["sample"].items():
        decision = screen.get(sample_id)
        if decision is None or any(
            row.get(field) != decision.get(field)
            for field in (
                "screen_status",
                "lra_admission_status",
                "reason_codes",
                "owned_comparable_age_claim_ids",
            )
        ):
            raise ValueError("Register sample screen differs")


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
        provenance.get("schema_version") != "swedish-source-register.v2"
        or provenance.get("source_snapshot") != captured.source_snapshot_id
        or provenance.get("relational_manifest_sha256")
        != captured.normalized_manifest_sha256
        or provenance.get("screen_sha256") != captured.screen_sha256
        or provenance.get("owner_evidence_status") != captured.owner_evidence_status
        or provenance.get("unresolved_inventory_occurrences")
        != captured.unresolved_inventory_occurrences
    ):
        raise ValueError("Register provenance differs from screen source authority")
    for field in ("query_sha256", "query_membership_sha256", "availability_sha256"):
        value = provenance.get(field)
        if (
            not isinstance(value, str)
            or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)
        ):
            raise ValueError("Register query provenance is invalid")
    captured_at = provenance.get("query_captured_at")
    if not isinstance(captured_at, str) or not captured_at:
        raise ValueError("Register query capture time is missing")
    rows = table.to_pylist()
    captured.source_evidence.assert_unchanged()
    _bind_source_roster(captured, rows)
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
    captured.source_evidence.assert_unchanged()
    if read_regular_file(path, max_bytes=128 * 1024 * 1024) != raw:
        raise ValueError("Register changed during source review")
    return RegisterBinding(
        expected_sha256,
        len(registered),
        len(assigned),
        len(registered) - len(assigned),
        provenance["query_sha256"],
        provenance["query_membership_sha256"],
        provenance["availability_sha256"],
        captured_at,
    )
