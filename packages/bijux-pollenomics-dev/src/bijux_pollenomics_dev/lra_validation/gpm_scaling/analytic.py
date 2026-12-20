"""Analytic point-receiver GPM annulus shape under positive parameters."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class HazardShape:
    """Interior hazard-scale maximum or a monotone zero-inner limit."""

    inner_power: float
    outer_power: float
    peak_hazard_coefficient: float | None
    interpretation: str


def point_annulus_shape(inner: float, outer: float, turbulence: float) -> HazardShape:
    """Characterize the exact-real curve, with approximate binary64 evaluation."""
    try:
        invalid = any(
            type(value) not in (int, float) or not math.isfinite(value)
            for value in (inner, outer, turbulence)
        )
    except OverflowError as error:
        raise ValueError(
            "Point-annulus parameters are numerically unresolved"
        ) from error
    if invalid or not 0 <= inner < outer or turbulence <= 0:
        raise ValueError("Require finite 0 <= inner < outer and positive turbulence")
    try:
        low, high = inner ** (turbulence / 2), outer ** (turbulence / 2)
    except OverflowError as error:
        raise ValueError("Distance powers are numerically unresolved") from error
    if not all(math.isfinite(value) for value in (low, high)) or not 0 <= low < high:
        raise ValueError("Distance powers are numerically unresolved")
    if inner == 0:
        return HazardShape(low, high, None, "monotone_to_one")
    if low == 0:
        raise ValueError("Positive inner distance power underflowed")
    try:
        peak = math.log1p((high - low) / low) / (high - low)
    except (OverflowError, ZeroDivisionError) as error:
        raise ValueError("Interior peak is numerically unresolved") from error
    if not math.isfinite(peak) or peak <= 0:
        raise ValueError("Interior peak is numerically unresolved")
    return HazardShape(low, high, peak, "unique_interior_maximum")
