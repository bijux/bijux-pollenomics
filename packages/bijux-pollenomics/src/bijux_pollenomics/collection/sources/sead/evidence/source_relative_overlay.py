"""Validate source-bound SEAD relative-period changes before projection.

The caller must independently authenticate and recompute the corrected claims
from the selected acquisition. This module checks the permitted transition; it
does not establish source ownership or redistribution rights.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
from typing import Any

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
    RELATIVE_AGE_BOUND_FIELDS,
    _normalized_period_label,
    relative_age_bounds_status,
    relative_period_source_interval,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
    source_interval_orientation,
)

from .chronology_overlay import _canonical, _index, _shared

_RELATIVE_FIELDS = frozenset(
    {
        "source_age_bounds",
        "source_age_bounds_status",
        "normalized_period_label",
        "interval_source",
    }
)


def validate_relative_source(age: Mapping[str, object], orientation: object) -> None:
    """Check each published derived field against its declared native inputs."""
    bounds = age.get("source_age_bounds")
    label = age.get("relative_age_label")
    description = age.get("relative_age_description")
    if (
        not isinstance(bounds, dict)
        or not isinstance(label, str)
        or not isinstance(description, str)
    ):
        raise ValueError("SEAD relative source fields differ")
    if set(bounds) - set(RELATIVE_AGE_BOUND_FIELDS) or any(
        isinstance(value, bool) for value in bounds.values()
    ):
        raise ValueError("SEAD relative source bounds differ")
    status = relative_age_bounds_status(bounds)
    if status == "invalid" or age.get("source_age_bounds_status") != status:
        raise ValueError("SEAD relative source bound status differs")
    if age.get("normalized_period_label") != _normalized_period_label(
        label, description
    ):
        raise ValueError("SEAD relative source label differs")
    interval, source = relative_period_source_interval(
        bounds, status, label, legacy_historical_years=True
    )
    endpoints = interval if interval is not None else (None, None)
    if (
        _canonical([age.get("time_start_bp"), age.get("time_end_bp")])
        != _canonical(list(endpoints))
        or age.get("interval_source") != source
        or orientation != source_interval_orientation(age)
    ):
        raise ValueError("SEAD relative source interval differs")


def reconcile_source_relative_rows(
    retained: Sequence[Mapping[str, object]],
    corrected: Sequence[Mapping[str, object]],
    *,
    expected_count: int,
) -> list[dict[str, Any]]:
    """Reconcile every identity and emit only source-validated permitted changes."""
    old, new = _index(retained, expected_count), _index(corrected, expected_count)
    if old.keys() != new.keys():
        raise ValueError("SEAD chronology identity sets differ")
    changes: list[dict[str, Any]] = []
    for identifier in sorted(old):
        original, revised = old[identifier], new[identifier]
        original_shared, original_age = _shared(original)
        revised_shared, revised_age = _shared(revised)
        relative = original.get("claim_type") == "relative_period"
        if relative:
            validate_relative_source(
                revised_age, revised.get("original_interval_orientation")
            )
            old_age_shared = original_shared["source_age_value"]
            new_age_shared = revised_shared["source_age_value"]
            if not isinstance(old_age_shared, dict) or not isinstance(
                new_age_shared, dict
            ):
                raise ValueError("SEAD relative source age differs")
            if (
                "source_age_bounds" in old_age_shared
                or "source_age_bounds_status" in old_age_shared
            ):
                raise ValueError("SEAD retained relative source schema differs")
            old_source, new_source = (
                old_age_shared.get("interval_source"),
                new_age_shared.get("interval_source"),
            )
            if old_source != new_source and (old_source, new_source) != (
                "relative_age_bounds",
                "unresolved",
            ):
                raise ValueError("SEAD relative source transition differs")
            for field in _RELATIVE_FIELDS:
                old_age_shared.pop(field, None)
                new_age_shared.pop(field, None)
        if _canonical(original_shared) != _canonical(revised_shared):
            raise ValueError(f"SEAD chronology nonderived fields differ: {identifier}")
        previous = [original_age[k] for k in ("time_start_bp", "time_end_bp")] + [
            original["original_interval_orientation"]
        ]
        current = [revised_age[k] for k in ("time_start_bp", "time_end_bp")] + [
            revised["original_interval_orientation"]
        ]
        if relative or _canonical(previous) != _canonical(current):
            change: dict[str, Any] = {
                "chronology_claim_id": identifier,
                "source_claim_sha256": hashlib.sha256(_canonical(original)).hexdigest(),
                "time_start_bp": current[0],
                "time_end_bp": current[1],
                "original_interval_orientation": current[2],
            }
            if relative:
                change["source_relative_fields"] = {
                    field: revised_age[field] for field in sorted(_RELATIVE_FIELDS)
                }
            changes.append(change)
    return changes
