"""Intersect finite age-support branches under independent offset bounds."""

from dataclasses import dataclass

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


@dataclass(frozen=True, slots=True)
class MaterialSupport:
    """Admitted age branches and offset for measured age = horizon + offset."""

    branches: tuple[Interval, ...]
    offset: Interval


def _merge(intervals: list[Interval]) -> tuple[Interval, ...]:
    ordered = sorted(intervals, key=lambda x: (x.lower, x.upper))
    result: list[Interval] = []
    for interval in ordered:
        if result and interval.lower <= result[-1].upper:
            result[-1] = Interval(
                result[-1].lower, max(result[-1].upper, interval.upper)
            )
        else:
            result.append(interval)
    return tuple(result)


def common_horizon(supports: tuple[MaterialSupport, ...]) -> tuple[Interval, ...]:
    """Compute all common ages on closed rational supports and box offsets.

    Each material independently admits any combination of its age and offset
    values. An empty result means these particular assumptions are incompatible.
    No sampling distribution or calibrated status is implied.
    """
    if not supports or any(not material.branches for material in supports):
        raise ValueError("A nonempty support for every material is required")
    feasible: tuple[Interval, ...] | None = None
    for material in supports:
        projected = _merge(
            [
                Interval(
                    branch.lower - material.offset.upper,
                    branch.upper - material.offset.lower,
                )
                for branch in material.branches
            ]
        )
        if feasible is None:
            feasible = projected
            continue
        intersection = []
        for first in feasible:
            for second in projected:
                lo, hi = max(first.lower, second.lower), min(first.upper, second.upper)
                if lo <= hi:
                    intersection.append(Interval(lo, hi))
        feasible = _merge(intersection)
    assert feasible is not None
    return feasible
