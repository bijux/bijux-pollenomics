"""Conditional exact simplex projections for declared component intervals."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Interval:
    """Finite rational component bounds with explicit endpoint inclusion."""

    lower: Fraction
    upper: Fraction
    lower_closed: bool = True
    upper_closed: bool = True


def project_group(
    intervals: Mapping[str, Interval], group: Sequence[str], total: Fraction
) -> Interval | None:
    """Project a declared bounded simplex onto one component-group sum.

    None means the declared intervals and total have no joint realization.
    Bounds and endpoint inclusion are assumptions supplied by the caller;
    neither source rounding rules nor source uncertainty are inferred here.
    """
    if type(total) is not Fraction or total <= 0 or not intervals:
        raise ValueError("A positive exact total and nonempty axis are required")
    if len(group) != len(set(group)) or not set(group) <= set(intervals):
        raise ValueError("Group identities must be unique and present")
    for interval in intervals.values():
        if (
            type(interval.lower) is not Fraction
            or type(interval.upper) is not Fraction
            or type(interval.lower_closed) is not bool
            or type(interval.upper_closed) is not bool
            or not 0 <= interval.lower <= interval.upper
            or (
                interval.lower == interval.upper
                and not (interval.lower_closed and interval.upper_closed)
            )
        ):
            raise ValueError("Component intervals must be nonempty and bounded")
    selected = [intervals[key] for key in group]
    complement = [value for key, value in intervals.items() if key not in set(group)]

    def lower(values: list[Interval]) -> Fraction:
        return sum((item.lower for item in values), Fraction())

    def upper(values: list[Interval]) -> Fraction:
        return sum((item.upper for item in values), Fraction())

    all_lower, all_upper = (
        lower(selected) + lower(complement),
        upper(selected) + upper(complement),
    )
    if (
        total < all_lower
        or total > all_upper
        or (total == all_lower and not all(x.lower_closed for x in intervals.values()))
        or (total == all_upper and not all(x.upper_closed for x in intervals.values()))
    ):
        return None
    selected_lower, selected_upper = lower(selected), upper(selected)
    complement_lower, complement_upper = lower(complement), upper(complement)
    lo = max(selected_lower, total - complement_upper)
    hi = min(selected_upper, total - complement_lower)
    lo_closed = (lo != selected_lower or all(x.lower_closed for x in selected)) and (
        lo != total - complement_upper or all(x.upper_closed for x in complement)
    )
    hi_closed = (hi != selected_upper or all(x.upper_closed for x in selected)) and (
        hi != total - complement_lower or all(x.lower_closed for x in complement)
    )
    return Interval(lo, hi, lo_closed, hi_closed)
