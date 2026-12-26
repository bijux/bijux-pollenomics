"""Replay a pinned source-concept lookup without promoting its scientific status."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

UNMATCHED_CEREAL_LEADS = frozenset({1947, 427, 416, 2941, 49802})
DIRECT_LABELS = frozenset({"Secale", "Cerealia-t"})


def read_policy(
    path: Path, expected_sha256: str, source_snapshot: str
) -> tuple[dict[tuple[int, str, str], str], bytes]:
    """Require the exact historical source snapshot and non-admitting lookup."""
    captured = read_regular_file(path, max_bytes=16 * 1024 * 1024)
    if sha256(captured).hexdigest() != expected_sha256:
        raise ValueError("Historical lookup differs from its declared pin")
    document = json.loads(captured)
    if (
        document.get("source_snapshot_id") != source_snapshot
        or document.get("scientific_admission_allowed") is not False
    ):
        raise ValueError("Historical lookup source or scientific posture differs")
    rows = document.get("rows")
    if not isinstance(rows, list):
        raise ValueError("Historical source concept roster is absent")
    targets: dict[tuple[int, str, str], str] = {}
    seen: dict[tuple[int, str, str], str | None] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Historical source concept is not an object")
        identity, name, unit = (
            row.get(key)
            for key in ("source_native_id", "source_reported_name", "source_unit")
        )
        if (
            type(identity) is not int
            or identity <= 0
            or not isinstance(name, str)
            or not isinstance(unit, str)
        ):
            raise ValueError("Historical source concept identity is invalid")
        key = identity, name, unit
        if row.get("scientific_admission_allowed") is not False:
            raise ValueError("Historical source concept admits science")
        target = row.get("author_lookup_target")
        if target is not None and not isinstance(target, str):
            raise ValueError("Historical lookup label is invalid")
        if key in seen and seen[key] != target:
            raise ValueError("Historical source tuple has conflicting lookup labels")
        seen[key] = target
        if target in DIRECT_LABELS:
            targets[key] = target
    if not targets:
        raise ValueError("Historical direct lookup is empty")
    return targets, captured


def classify_occurrences(
    counts: dict[str, Any], targets: dict[tuple[int, str, str], str]
) -> list[dict[str, Any]]:
    """Preserve every direct/unmatched occurrence, including explicit zero."""
    rows = []
    for source in counts["observations"]:
        if (
            source["source_use_status"] != "permitted"
            or source.get("native_pollen_status") != "literal_source_pollen"
        ):
            continue
        identity = source.get("source_taxon_id")
        name, unit = source.get("source_reported_name"), source.get("source_unit")
        if (
            type(identity) is not int
            or identity <= 0
            or not isinstance(name, str)
            or not isinstance(unit, str)
        ):
            continue
        key = identity, name, unit
        lookup = targets.get(key)
        if lookup not in DIRECT_LABELS and not (
            source.get("source_taxon_id") in UNMATCHED_CEREAL_LEADS
            and source.get("source_unit") == "NISP"
        ):
            continue
        if (
            source.get("numeric_status") != "nonnegative_integer"
            or source.get("reader_count_status") != "count_candidate"
        ):
            rows.append(
                {
                    **source,
                    "historical_lookup": lookup or "unmatched",
                    "historical_count": None,
                    "historical_status": "reader_refused",
                }
            )
            continue
        rows.append(
            {
                **source,
                "historical_lookup": lookup or "unmatched",
                "historical_count": int(source["exact_integer"]),
                "historical_status": "reported_positive"
                if int(source["exact_integer"]) > 0
                else "reported_zero",
            }
        )
    return rows
