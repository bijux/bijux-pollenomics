"""Conditional bounds for a synthetic constant-accumulation activity model."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class ActivityInterval:
    """A closed, nonnegative activity interval; zero is not a valid activity."""

    lower: Fraction
    upper: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.lower) is not Fraction
            or type(self.upper) is not Fraction
            or self.lower < 0
            or self.upper < self.lower
        ):
            raise ValueError("activity bounds must be ordered nonnegative fractions")


@dataclass(frozen=True, slots=True)
class RateBounds:
    """Sharp rate infimum and supremum in symbolic log-ratio form.

    A finite bound equals ``scale / log(ratio)``. ``maximum_ratio=None``
    denotes an unbounded activity ratio and rate infimum zero. A
    ``minimum_ratio`` of one denotes an infinite rate supremum.
    """

    scale: Fraction
    maximum_ratio: Fraction | None
    minimum_ratio: Fraction


def rectangular_rate_bounds(
    shallower: ActivityInterval,
    deeper: ActivityInterval,
    *,
    decay: Fraction,
    mass_gap: Fraction,
) -> RateBounds:
    """Bound the rate on a closed activity box with strict physical ordering.

    The joint set contains all pairs in the declared box with both activities
    positive and shallower activity strictly greater than deeper activity.
    Bounds are infimum/supremum and need not be attained at a zero or equal
    activity boundary. No unreported dependence inside the box is assumed.
    """
    if (
        type(shallower) is not ActivityInterval
        or type(deeper) is not ActivityInterval
        or type(decay) is not Fraction
        or type(mass_gap) is not Fraction
        or decay <= 0
        or mass_gap <= 0
    ):
        raise ValueError("positive decay and mass gap with activity intervals required")
    if deeper.upper <= 0 or shallower.upper <= deeper.lower:
        raise ValueError("no positive strictly decreasing activity pair is admitted")
    maximum_ratio = None if deeper.lower == 0 else shallower.upper / deeper.lower
    minimum_ratio = (
        Fraction(1)
        if shallower.lower <= deeper.upper
        else shallower.lower / deeper.upper
    )
    return RateBounds(decay * mass_gap, maximum_ratio, minimum_ratio)


def paired_rate_bounds(
    pairs: tuple[tuple[Fraction, Fraction], ...],
    *,
    decay: Fraction,
    mass_gap: Fraction,
) -> RateBounds:
    """Bound a finite joint activity set without forming cross-pairs."""
    if (
        type(decay) is not Fraction
        or type(mass_gap) is not Fraction
        or decay <= 0
        or mass_gap <= 0
        or not pairs
        or any(
            type(a) is not Fraction or type(b) is not Fraction or b <= 0 or a <= b
            for a, b in pairs
        )
    ):
        raise ValueError("positive, strictly decreasing joint pairs are required")
    ratios = tuple(a / b for a, b in pairs)
    return RateBounds(decay * mass_gap, max(ratios), min(ratios))
