"""Finite angular-mask bounds under one shared exact transport measure."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class MaskExtremes:
    """Extremal weighted means and allocations for a fixed retained mass."""

    minimum: Fraction
    maximum: Fraction
    minimum_allocation: tuple[Fraction, ...]
    maximum_allocation: tuple[Fraction, ...]


def mask_extremes(
    capacities: tuple[Fraction, ...],
    coefficients: tuple[Fraction, ...],
    retained: Fraction,
) -> MaskExtremes:
    """Fill lowest/highest coefficients first; the last sector may be partial.

    Coefficients may be signed, including a combined taxon contrast. A single
    allocation must apply to the entire contrast. These are finite-sector
    transport-mass bounds, not a statement about a spatial shoreline or disk.
    """
    if not capacities or len(capacities) != len(coefficients):
        raise ValueError(
            "Sector capacities and coefficients require the same nonempty axis"
        )
    if not all(isinstance(v, Fraction) for v in (*capacities, *coefficients, retained)):
        raise ValueError("Sector inputs must be exact fractions")
    if any(value < 0 for value in capacities) or not 0 < retained <= sum(capacities):
        raise ValueError(
            "Retained mass must be positive and within total sector capacity"
        )

    def fill(reverse: bool) -> tuple[Fraction, tuple[Fraction, ...]]:
        allocation = [Fraction(0)] * len(capacities)
        remaining = retained
        for index in sorted(
            range(len(capacities)), key=coefficients.__getitem__, reverse=reverse
        ):
            value = min(capacities[index], remaining)
            allocation[index] = value
            remaining -= value
        mean = (
            sum(
                (x * y for x, y in zip(allocation, coefficients, strict=True)),
                Fraction(0),
            )
            / retained
        )
        return mean, tuple(allocation)

    low, low_allocation = fill(False)
    high, high_allocation = fill(True)
    return MaskExtremes(low, high, low_allocation, high_allocation)
