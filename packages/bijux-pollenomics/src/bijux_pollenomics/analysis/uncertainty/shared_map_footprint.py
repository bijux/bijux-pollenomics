"""Bounds on overlap between a map and the union of two other maps."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class FootprintBounds:
    """Attainable union and common-coverage extrema in a divisible area model."""

    union_min: Fraction
    union_max: Fraction
    common_min: Fraction
    common_max: Fraction


def shared_footprint(
    total: Fraction,
    first: Fraction,
    second: Fraction,
    third: Fraction,
    *,
    second_third_disjoint: bool = False,
) -> FootprintBounds:
    """Bound A ∩ (B ∪ C) with exact areas on one common domain.

    The domain is divisible and only the three areas are constrained. The
    optional disjointness is an additional assumption, not inferred from map
    labels. Coverage is not a vegetation fraction or a distance-weighted area.
    """
    values = (total, first, second, third)
    if (
        any(type(value) is not Fraction for value in values)
        or total <= 0
        or any(not 0 <= area <= total for area in values[1:])
        or type(second_third_disjoint) is not bool
    ):
        raise ValueError("exact nonnegative map areas on a positive domain required")
    if second_third_disjoint and second + third > total:
        raise ValueError("disjoint map areas exceed the common domain")
    union_min = second + third if second_third_disjoint else max(second, third)
    union_max = min(total, second + third)
    return FootprintBounds(
        union_min,
        union_max,
        max(Fraction(), first + union_min - total),
        min(first, union_max),
    )
