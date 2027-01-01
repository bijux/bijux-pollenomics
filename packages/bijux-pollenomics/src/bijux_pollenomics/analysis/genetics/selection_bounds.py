"""Finite selection-ratio sensitivity for a binary population composition."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Witness:
    """An attainable population proportion and positive inclusion probabilities."""

    population: Fraction
    inclusion_zero: Fraction
    inclusion_one: Fraction


def selection_bounds(
    selected: Fraction, ratio_lo: Fraction, ratio_hi: Fraction
) -> tuple[Witness, Witness]:
    """Bound the population proportion given a positive inclusion-ratio interval.

    The selection ratio is P(included|group 1) / P(included|group 0).
    The returned endpoints include attaining inclusion-probability witnesses.
    """
    if (
        any(type(x) is not Fraction for x in (selected, ratio_lo, ratio_hi))
        or not 0 <= selected <= 1
        or not 0 < ratio_lo <= ratio_hi
    ):
        raise ValueError(
            "An exact selected proportion and positive ratio bounds are required"
        )

    def witness(ratio: Fraction) -> Witness:
        population = selected / (selected + ratio * (1 - selected))
        inclusion_zero = min(Fraction(1), 1 / ratio)
        return Witness(population, inclusion_zero, ratio * inclusion_zero)

    return witness(ratio_hi), witness(ratio_lo)
