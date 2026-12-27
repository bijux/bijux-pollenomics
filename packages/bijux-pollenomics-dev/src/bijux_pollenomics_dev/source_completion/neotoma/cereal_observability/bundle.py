"""Encode and independently read a private source-reporting evidence bundle."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import stat
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ...pollen_count_balance.products import csv_bytes
from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from .inventory import row_identity
from .persistence import shared_reporting_outcomes
from .products import (
    effort_controls,
    effort_curves,
    effort_rows,
    parquet_bytes,
    status_raster,
)
from .recovery import assess_recovery
from .reporting import STATUSES, _number
from .summaries import reader_trace, summarize

SCHEMA = "cereal-reporting-observability.v1"
PEERS: frozenset[str] = frozenset(
    {
        "cereal-observability.parquet",
        "status-raster.svg",
        "detection-effort.csv",
        "effort-curves.svg",
        "status-totals.json",
        "source-review.json",
        "recovery-priority.json",
        "persistence.json",
        "effort-controls.json",
    }
)


def json_bytes(value: Any) -> bytes:
    """Preserve source Decimal numbers and JSON primitive types."""
    return (native_json_text(value) + "\n").encode()


def _persistence(sample_count: int) -> dict[str, Any]:
    result = shared_reporting_outcomes([], None, evidence_reference=None)
    result.update(
        reason="qualified_shared_reporting_protocol_and_paired_endpoint_roster_unavailable",
        changed_sites=None,
        assessed_sites=0,
        eligible_effort_samples=0,
        unassessed_samples=sample_count,
    )
    return result


def _recovery(inventory: dict[str, Any], review: dict[str, Any]) -> dict[str, Any]:
    if (
        review["original"].get("status")
        == "unavailable_independent_source_correspondence"
    ):
        if review["original"]["rows"]:
            raise ValueError("Unavailable original source still carries admitted cells")
        return {
            "status": "incomparable_source_use_or_correspondence_unavailable",
            "candidate": None,
            "decision_gain_best": None,
            "decision_gain_worst": None,
        }
    return assess_recovery(inventory, review["windows"], review["original"])


def encode_bundle(
    inventory: dict[str, Any], source_review: dict[str, Any], metadata: dict[str, Any]
) -> dict[str, bytes]:
    """Render qualified inputs; this pure call grants no source or export use."""
    summary = summarize(inventory, source_review["windows"])
    recovery = _recovery(inventory, source_review)
    persistence = _persistence(len(inventory["samples"]))
    source_review = {
        **source_review,
        "inventory": {key: value for key, value in inventory.items() if key != "rows"},
    }
    peers = {
        "cereal-observability.parquet": parquet_bytes(inventory["rows"], metadata),
        "status-raster.svg": status_raster(summary, metadata),
        "detection-effort.csv": csv_bytes(effort_rows(inventory)),
        "effort-curves.svg": effort_curves(metadata),
        "status-totals.json": json_bytes(summary),
        "source-review.json": json_bytes(source_review),
        "recovery-priority.json": json_bytes(recovery),
        "persistence.json": json_bytes(persistence),
        "effort-controls.json": json_bytes(effort_controls()),
    }
    manifest = {
        "schema_version": SCHEMA,
        "metadata": metadata,
        "query_slots": len(inventory["rows"]),
        "samples": len(inventory["samples"]),
        "concepts": len(inventory["vocabulary"]),
        "products_sha256": {
            name: sha256(raw).hexdigest() for name, raw in sorted(peers.items())
        },
    }
    peers["manifest.json"] = json_bytes(manifest)
    return peers


def _validate_rows(rows: list[dict[str, Any]], inventory: dict[str, Any]) -> None:
    samples = {row["sample_id"]: row for row in inventory["samples"]}
    concepts = {row["source_native_id"]: row for row in inventory["vocabulary"]}
    expected = {(sid, native) for sid in samples for native in concepts}
    seen = set()
    for row in rows:
        key = (row["sample_id"], row["native_taxon_id"])
        if (
            type(row["native_taxon_id"]) is not int
            or key not in expected
            or key in seen
            or row["row_id"] != row_identity(*key)
        ):
            raise ValueError("Reporting table changes its complete query population")
        seen.add(key)
        owner = samples[key[0]]
        if any(
            row[name] != owner[name]
            for name in ("dataset_id", "collection_unit_id", "site_id", "country_code")
        ):
            raise ValueError("Reporting table changes native ownership")
        concept = concepts[key[1]]
        if (row["source_name"], row["source_unit"]) != (
            concept["source_reported_name"],
            concept["source_unit"],
        ):
            raise ValueError("Reporting table changes its declared native concept")
        if row["source_use_status"] != "permitted" and any(
            row[name] is not None
            for name in (
                "native_value",
                "reported_value",
                "native_observation_ids_json",
                "native_source_locators_json",
                "original_status",
            )
        ):
            raise ValueError("Refused count source retains admitted cell details")
        if (
            row["identification_status"]
            != "needs_discussion_no_scientific_or_cultivation_admission"
        ):
            raise ValueError(
                "Reporting table promotes an unresolved source identification"
            )
        if (
            row["independent_trials"] is not None
            or row["detection_probability"] is not None
        ):
            raise ValueError("Reporting table invents unqualified source effort")
        for state, value in (
            (row["native_status"], row["native_value"]),
            (row["reporting_status"], row["reported_value"]),
        ):
            if state not in STATUSES:
                raise ValueError("Reporting table has an unknown state")
            number = _number(value)
            if state == "recorded_positive" and (number is None or number <= 0):
                raise ValueError("Reported positive has no positive source value")
            if state in {"recorded_zero", "implicit_zero"} and number != 0:
                raise ValueError("Reported zero has no zero source value")
            if (
                state in {"unavailable", "unreported", "not_measured"}
                and value is not None
            ):
                raise ValueError(
                    "Unavailable source state retains an admitted numeric value"
                )
    if seen != expected:
        raise ValueError("Reporting table omits a registered sample/concept slot")


def read_bundle(directory: Path, trusted_manifest_sha256: str) -> dict[str, Any]:
    """Authenticate issued private bytes and recheck their reporting semantics.

    A successful read is not a fresh permission transaction, a scientific
    identification decision, or an authorization to publish the source rows.
    """
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    if len(trusted_manifest_sha256) != 64 or any(
        c not in "0123456789abcdef" for c in trusted_manifest_sha256
    ):
        raise ValueError("An independently trusted manifest SHA256 is required")
    info = directory.stat(follow_symlinks=False)
    if directory.is_symlink() or not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
        raise ValueError("Reporting bundle is not an ordinary private directory")
    if frozenset(path.name for path in directory.iterdir()) != PEERS | frozenset(
        {"manifest.json"}
    ):
        raise ValueError("Reporting bundle peer roster differs")
    for name in PEERS | {"manifest.json"}:
        if (directory / name).stat(follow_symlinks=False).st_mode & 0o077:
            raise ValueError("Reporting peer is not private")
    raw_manifest = read_regular_file(
        directory / "manifest.json", max_bytes=128 * 1024 * 1024
    )
    if sha256(raw_manifest).hexdigest() != trusted_manifest_sha256:
        raise ValueError("Reporting manifest differs from its trusted issued identity")
    manifest = decode_neotoma_source(raw_manifest)
    if (
        manifest["schema_version"] != SCHEMA
        or frozenset(manifest["products_sha256"]) != PEERS
    ):
        raise ValueError("Reporting schema or declared peer roster differs")
    peers = {
        name: read_regular_file(directory / name, max_bytes=128 * 1024 * 1024)
        for name in PEERS
    }
    if any(
        sha256(raw).hexdigest() != manifest["products_sha256"][name]
        for name, raw in peers.items()
    ):
        raise ValueError("Reporting peer differs from the issued manifest")
    table = pq.read_table(pa.BufferReader(peers["cereal-observability.parquet"]))
    table_metadata = decode_neotoma_source(
        table.schema.metadata[b"bijux.cereal_observability"]
    )
    if json_bytes(table_metadata) != json_bytes(manifest["metadata"]):
        raise ValueError("Reporting table and manifest source identities differ")
    rows = table.to_pylist()
    source_review = decode_neotoma_source(peers["source-review.json"])
    inventory = {**source_review["inventory"], "rows": rows}
    _validate_rows(rows, inventory)
    if any(
        type(manifest[key]) is not int or manifest[key] != expected
        for key, expected in (
            ("query_slots", len(rows)),
            ("samples", len(inventory["samples"])),
            ("concepts", len(inventory["vocabulary"])),
        )
    ):
        raise ValueError("Reporting support counts differ")
    summary = summarize(inventory, source_review["windows"])
    recovery = _recovery(inventory, source_review)
    expected = {
        "status-totals.json": json_bytes(summary),
        "recovery-priority.json": json_bytes(recovery),
        "status-raster.svg": status_raster(summary, manifest["metadata"]),
        "detection-effort.csv": csv_bytes(effort_rows(inventory)),
        "effort-curves.svg": effort_curves(manifest["metadata"]),
        "effort-controls.json": json_bytes(effort_controls()),
        "persistence.json": json_bytes(_persistence(len(inventory["samples"]))),
    }
    if any(peers[name] != raw for name, raw in expected.items()):
        raise ValueError(
            "Reporting figures, totals or effort rows contradict the source table"
        )
    # Read again after semantic validation; never accept a mid-read replacement.
    if read_regular_file(
        directory / "manifest.json", max_bytes=128 * 1024 * 1024
    ) != raw_manifest or any(
        read_regular_file(directory / name, max_bytes=128 * 1024 * 1024) != raw
        for name, raw in peers.items()
    ):
        raise ValueError("Reporting bundle changed during readback")
    return {
        "manifest": manifest,
        "rows": rows,
        "inventory": inventory,
        "summary": summary,
        "recovery": recovery,
        "persistence": decode_neotoma_source(peers["persistence.json"]),
    }


def trace_bundle(
    directory: Path, trusted_manifest_sha256: str, row_id: str
) -> dict[str, Any]:
    """Trace exact included/unavailable values through the authenticated reader."""
    return reader_trace(read_bundle(directory, trusted_manifest_sha256)["rows"], row_id)
