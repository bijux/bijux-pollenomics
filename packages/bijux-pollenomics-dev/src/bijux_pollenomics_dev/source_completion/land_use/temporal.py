"""Compare explicit temporal supports without inventing model observations."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class LabelCoverage:
    """Availability of integer point labels, not durations or interval means."""

    requested: int
    available: int
    status: str


def annual_label_coverage(
    lower: int, upper: int, first: int, last: int
) -> LabelCoverage:
    """Classify half-open BP labels against an inclusive annual-label axis."""
    if any(type(value) is not int for value in (lower, upper, first, last)):
        raise ValueError("Annual labels must be integers")
    if lower >= upper or first > last:
        raise ValueError("Annual label bounds are invalid")
    requested = upper - lower
    available = max(0, min(upper, last + 1) - max(lower, first))
    status = (
        "complete_labels"
        if available == requested
        else "partial_labels"
        if available
        else "no_labels"
    )
    return LabelCoverage(requested, available, status)


def historical_year_to_bp(year: int, era: str) -> int:
    """Convert a nonzero historical BCE/CE year to BP using astronomical years."""
    if type(year) is not int or year < 1 or era not in {"BCE", "CE"}:
        raise ValueError(
            "A positive historical year and explicit BCE/CE era are required"
        )
    astronomical = year if era == "CE" else 1 - year
    return 1950 - astronomical


def bp_to_historical_year(bp: int) -> tuple[int, str]:
    """Convert an integer BP coordinate to a nonzero historical year and era."""
    if type(bp) is not int:
        raise ValueError("BP must be an integer coordinate")
    astronomical = 1950 - bp
    return (astronomical, "CE") if astronomical > 0 else (1 - astronomical, "BCE")


def annual_step_mean(
    values: Mapping[int, Fraction], lower: int, upper: int
) -> Fraction:
    """Average every label only under a declared equal-year step convention."""
    if type(lower) is not int or type(upper) is not int or lower >= upper:
        raise ValueError("Annual step window is invalid")
    if any(
        type(k) is not int or type(v) is not Fraction or not 0 <= v <= 1
        for k, v in values.items()
    ):
        raise ValueError(
            "Annual source values require integer labels and unit fractions"
        )
    if not all(year in values for year in range(lower, upper)):
        raise ValueError("Annual step window has missing values")
    return sum((values[year] for year in range(lower, upper)), Fraction()) / (
        upper - lower
    )


def bounded_mean(
    known_sum: Fraction, known_count: int, total_count: int
) -> tuple[Fraction, Fraction]:
    """Bound missing unit-fraction samples under explicit equal-weight assumptions."""
    if (
        type(known_sum) is not Fraction
        or type(known_count) is not int
        or type(total_count) is not int
    ):
        raise ValueError("Bounds require exact unit-fraction counts")
    if (
        total_count <= 0
        or not 0 <= known_count <= total_count
        or not 0 <= known_sum <= known_count
    ):
        raise ValueError("Known exposure is inconsistent")
    return known_sum / total_count, (
        known_sum + total_count - known_count
    ) / total_count


def linear_mean(
    points: Sequence[tuple[int, Fraction]], lower: int, upper: int, max_gap: int
) -> Fraction:
    """Integrate a declared piecewise-linear series without gaps or extrapolation."""
    if (
        type(lower) is not int
        or type(upper) is not int
        or type(max_gap) is not int
        or lower >= upper
        or max_gap <= 0
    ):
        raise ValueError("Linear interpolation window or maximum gap is invalid")
    if len(points) < 2 or any(
        type(t) is not int or type(v) is not Fraction or not 0 <= v <= 1
        for t, v in points
    ):
        raise ValueError("Linear interpolation requires at least two valid points")
    if any(points[i][0] >= points[i + 1][0] for i in range(len(points) - 1)):
        raise ValueError("Source points must be unique and ascending")
    if lower < points[0][0] or upper > points[-1][0]:
        raise ValueError("Linear interpolation does not extrapolate")
    integral = Fraction()
    for (a, va), (b, vb) in zip(points, points[1:], strict=False):
        lo, hi = max(a, lower), min(b, upper)
        if lo >= hi:
            continue
        if b - a > max_gap:
            raise ValueError("Linear interpolation gap exceeds the declared limit")
        v_lo = va + (vb - va) * Fraction(lo - a, b - a)
        v_hi = va + (vb - va) * Fraction(hi - a, b - a)
        integral += (v_lo + v_hi) * Fraction(hi - lo, 2)
    return integral / (upper - lower)
