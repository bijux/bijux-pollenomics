"""Compare retained modeled window means without interpolating missing support."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
from math import isfinite
from typing import Any


def adjacent_changes(
    rows: Sequence[Mapping[str, Any]], metric: str
) -> list[dict[str, Any]]:
    """Compare consecutive source windows, preserving absent values and ties.

    An arithmetic sign applies to supplied modeled means; it does not establish
    the direction under chronology or model uncertainty.
    """
    ordered = sorted(rows, key=lambda row: row["younger_bp"])
    for row in ordered:
        start, end = row["younger_bp"], row["older_bp"]
        if type(start) is not int or type(end) is not int or start < 0 or start >= end:
            raise ValueError("Source window bounds must be ordered integer years BP")
        status, value = row["status"], row.get(metric)
        if status not in {"eligible", "invalid", "no_data"}:
            raise ValueError("Unknown source status")
        if status != "eligible" and value is not None:
            raise ValueError("Unavailable source cannot have a modeled value")
        if status == "eligible" and (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
            or not 0 <= value <= 100
        ):
            raise ValueError("Eligible source requires finite modeled cover")
    if len({(r["younger_bp"], r["older_bp"]) for r in ordered}) != len(ordered):
        raise ValueError("Duplicate window identity")
    result = []
    for young, old in zip(ordered, ordered[1:], strict=False):
        if young["older_bp"] != old["younger_bp"]:
            raise ValueError("Source windows are not adjacent")
        a, b = young.get(metric), old.get(metric)
        if a is None or b is None:
            change, direction = None, "unavailable"
        else:
            if any(
                isinstance(v, bool)
                or not isinstance(v, (int, float))
                or not isfinite(v)
                for v in (a, b)
            ):
                raise ValueError("Modeled means must be finite numbers")
            exact = Fraction(a) - Fraction(b)
            change = float(exact)
            direction = "increase" if exact > 0 else "decrease" if exact < 0 else "tie"
        result.append(
            {
                "younger_start_bp": young["younger_bp"],
                "younger_end_bp": young["older_bp"],
                "older_start_bp": old["younger_bp"],
                "older_end_bp": old["older_bp"],
                "younger_duration_years": young["older_bp"] - young["younger_bp"],
                "older_duration_years": old["older_bp"] - old["younger_bp"],
                "change_pp": change,
                "direction": direction,
                "rate_pp_per_year": None,
                "rate_status": "not_estimated_from_window_means",
            }
        )
    return result


def recent_turning(changes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Describe sign patterns, not an exact onset, across seven recent changes."""
    if len(changes) != 7:
        raise ValueError("Seven adjacent changes are required")
    latest = changes[0]["direction"]
    earlier = [change["direction"] for change in changes[1:]]
    if any(
        direction not in {"increase", "decrease", "tie", "unavailable"}
        for direction in [latest, *earlier]
    ):
        raise ValueError("Unknown transition direction")
    count = (
        sum(direction == latest for direction in earlier)
        if latest not in {"unavailable", "tie"}
        else None
    )
    result: dict[str, Any] = {
        "latest_direction": latest,
        "earlier_same_direction": count,
        "earlier_observed": sum(x != "unavailable" for x in earlier),
        "earlier_unavailable": earlier.count("unavailable"),
        "earlier_tied": earlier.count("tie"),
        "timing_status": "unresolved",
        "contrast_span_younger_bp": None,
        "contrast_span_older_bp": None,
    }
    if latest in {"unavailable", "tie"}:
        result["timing_status"] = "latest_unavailable_or_tied"
        return result
    for index, direction in enumerate(earlier, start=1):
        if direction in {"unavailable", "tie"}:
            result["timing_status"] = "intervening_gap_or_tie"
            return result
        if direction != latest:
            result.update(
                {
                    "timing_status": "mean_sign_reversal",
                    "contrast_span_younger_bp": changes[index - 1]["younger_start_bp"],
                    "contrast_span_older_bp": changes[index]["older_end_bp"],
                }
            )
            return result
    result["timing_status"] = "older_boundary_censored"
    return result


def membership_boundaries(ages: Mapping[str, int], width: int) -> list[dict[str, Any]]:
    """Enumerate changes for integer-BP lower endpoints of [lower, lower + width)."""
    if (
        type(width) is not int
        or width <= 0
        or any(
            not isinstance(k, str) or not k or type(v) is not int
            for k, v in ages.items()
        )
    ):
        raise ValueError("A positive integer width and keyed integer ages are required")
    boundaries = sorted(
        {point for age in ages.values() for point in (age - width + 1, age + 1)}
    )

    def members(lower: int) -> list[str]:
        return sorted(key for key, age in ages.items() if lower <= age < lower + width)

    return [
        {"lower_bp": value, "before": members(value - 1), "at": members(value)}
        for value in boundaries
    ]
