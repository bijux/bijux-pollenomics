"""Exact two-receiver gradient bounds under a shared calibration family."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

Q = Fraction
Status = Literal["positive", "negative", "crosses_zero", "infeasible"]


@dataclass(frozen=True)
class GradientSet:
    """Sharp beta extrema and component intervals over shared-scale scenarios."""

    lower: Q | None
    upper: Q | None
    status: Status
    feasible_scales: tuple[Q, ...]
    by_scale: tuple[tuple[Q, Q, Q], ...]


def _fraction(value: object, name: str, *, nonnegative: bool = True) -> Q:
    if type(value) is not Q or (nonnegative and value < 0):
        raise ValueError(f"{name} must be an exact admissible fraction")
    return value


def _cover_interval(observed: Q, error: Q, scale: Q) -> tuple[Q, Q] | None:
    low, high = (
        max(Q(0), (observed - error) / scale),
        min(Q(1), (observed + error) / scale),
    )
    return None if low > high else (low, high)


def gradient_bounds(
    south: Q, north: Q, *, scales: tuple[Q, ...], nuisance: Q, error: Q
) -> GradientSet:
    """Bound beta with one shared scale, physical covers and bounded nuisance."""
    south = _fraction(south, "south observation")
    north = _fraction(north, "north observation")
    nuisance = _fraction(nuisance, "nuisance bound")
    error = _fraction(error, "observation error")
    if (
        not isinstance(scales, tuple)
        or not scales
        or any(type(scale) is not Q or scale <= 0 for scale in scales)
        or len(set(scales)) != len(scales)
    ):
        raise ValueError(
            "a nonempty retained set of unique positive scales is required"
        )
    intervals: list[tuple[Q, Q, Q]] = []
    for scale in scales:
        s = _cover_interval(south, error, scale)
        n = _cover_interval(north, error, scale)
        if s is not None and n is not None:
            intervals.append(
                ((n[0] - s[1]) / 2 - nuisance, (n[1] - s[0]) / 2 + nuisance, scale)
            )
    if not intervals:
        return GradientSet(None, None, "infeasible", (), ())
    low = min(row[0] for row in intervals)
    high = max(row[1] for row in intervals)
    status: Status = (
        "positive" if low > 0 else "negative" if high < 0 else "crosses_zero"
    )
    return GradientSet(
        low, high, status, tuple(row[2] for row in intervals), tuple(intervals)
    )


def independent_scale_witness(south: Q, north: Q, south_scale: Q, north_scale: Q) -> Q:
    """Return beta when two receiver scales are allowed to differ and u=0."""
    for name, value in (
        ("south", south),
        ("north", north),
        ("south scale", south_scale),
        ("north scale", north_scale),
    ):
        _fraction(value, name)
    if south_scale == 0 or north_scale == 0:
        raise ValueError("scales must be positive")
    south_cover, north_cover = south / south_scale, north / north_scale
    if south_cover > 1 or north_cover > 1:
        raise ValueError("the resulting covers must lie in [0,1]")
    return (north_cover - south_cover) / 2
