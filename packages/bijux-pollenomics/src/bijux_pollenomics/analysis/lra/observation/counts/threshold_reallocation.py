"""Exact minimum count reallocation for a stated binary fraction decision."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Reallocation:
    """The minimum number moved and an attaining alternative count vector."""

    moved: int
    indicator: int
    other: int
    exceeds_threshold: bool


def minimum_reallocation(
    indicator: int, other: int, threshold: Fraction
) -> Reallocation | None:
    """Change the decision indicator/(indicator+other) > threshold if possible.

    One operation moves one count between indicator and other, holding the
    observed total fixed. A value exactly at the threshold is not above it.
    None means no opposite decision exists under this two-category rule.
    This stress test is neither a sampling probability nor an error claim.
    """
    if (
        type(indicator) is not int
        or type(other) is not int
        or indicator < 0
        or other < 0
        or indicator + other == 0
        or type(threshold) is not Fraction
        or not 0 <= threshold <= 1
    ):
        raise ValueError(
            "nonnegative integer counts with positive total and unit threshold required"
        )
    total = indicator + other
    cutoff = (threshold.numerator * total) // threshold.denominator
    above = indicator > cutoff
    if above:
        alternative = cutoff
    elif cutoff < total:
        alternative = cutoff + 1
    else:
        return None
    return Reallocation(
        abs(indicator - alternative), alternative, total - alternative, not above
    )
