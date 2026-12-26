"""Describe source-point membership without collapsing age intervals."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .claims import classify_claim


def recent_window(claim: Mapping[str, Any]) -> dict[str, Any]:
    """Describe a claim against the explicit half-open [0, 100) BP window.

    A negative source point remains separate, even when a coring date is later
    than 1950. Point membership is not a chronology or scientific decision.
    """
    category = classify_claim(claim)
    if category not in {
        "negative_source_point",
        "nonnegative_point_crossing_zero",
        "nonnegative_source_point",
    }:
        return {
            "point_window": "unresolved",
            "interval_support": "unresolved",
            "crossed_boundaries_bp": [],
            "chronology_selected": False,
        }
    point = claim["source_age_value"]
    younger, older = claim.get("source_age_younger"), claim.get("source_age_older")
    if point < 0:
        point_window = "post_1950_source_point"
    elif point < 100:
        point_window = "0_to_100_bp"
    else:
        point_window = "outside_recent_window"
    if younger is None and older is None:
        support = "point_only_no_source_interval"
        crossed: list[int] = []
    elif younger is None or older is None:
        raise ValueError("Partial source interval cannot assign window support")
    else:
        crossed = [boundary for boundary in (0, 100) if younger < boundary <= older]
        support = (
            "source_interval_spans_boundaries"
            if crossed
            else "source_interval_within_one_region"
        )
    return {
        "point_window": point_window,
        "interval_support": support,
        "crossed_boundaries_bp": crossed,
        "chronology_selected": False,
    }
