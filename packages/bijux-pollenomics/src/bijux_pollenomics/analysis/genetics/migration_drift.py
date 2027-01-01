"""Exact finite migration and drift observation laws for synthetic controls."""

from dataclasses import dataclass
from fractions import Fraction
from math import comb


@dataclass(frozen=True)
class Demography:
    """Haploid gene-copy slots, initial count, migration and donor frequency."""

    slots: int
    initial: int
    migration: Fraction
    donor: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.slots) is not int
            or not 1 <= self.slots <= 40
            or type(self.initial) is not int
            or not 0 <= self.initial <= self.slots
            or type(self.migration) is not Fraction
            or not 0 <= self.migration <= 1
            or type(self.donor) is not Fraction
            or not 0 <= self.donor <= 1
        ):
            raise ValueError(
                "a finite population and unit interval parameters are required"
            )


def observation_law(
    model: Demography, generations: int, sample: int
) -> tuple[Fraction, ...]:
    """Return the full exact sample-count law after the stated generations.

    Each offspring gene copy independently chooses the allele from a mixture
    of local parents and a fixed donor. Sampling is independent with replacement
    conditional on the final finite population. This synthetic law does not
    infer historical migration, age or sample selection.
    """
    if type(generations) is not int or not 0 <= generations <= 10:
        raise ValueError("generations must be between zero and ten")
    if type(sample) is not int or not 1 <= sample <= 40:
        raise ValueError("sample must be between one and forty")
    states = [Fraction()] * (model.slots + 1)
    states[model.initial] = Fraction(1)
    for _ in range(generations):
        updated = [Fraction()] * (model.slots + 1)
        for count, mass in enumerate(states):
            q = (1 - model.migration) * Fraction(
                count, model.slots
            ) + model.migration * model.donor
            for nxt in range(model.slots + 1):
                updated[nxt] += (
                    mass
                    * comb(model.slots, nxt)
                    * q**nxt
                    * (1 - q) ** (model.slots - nxt)
                )
        states = updated
    law = [Fraction()] * (sample + 1)
    for count, mass in enumerate(states):
        p = Fraction(count, model.slots)
        for observed in range(sample + 1):
            law[observed] += (
                mass
                * comb(sample, observed)
                * p**observed
                * (1 - p) ** (sample - observed)
            )
    return tuple(law)


def moments(model: Demography, generations: int) -> tuple[Fraction, Fraction]:
    """Exact first and second raw moments from a two-draw observation law."""
    zero, one, two = observation_law(model, generations, 2)
    assert zero + one + two == 1
    return (one + 2 * two) / 2, two


def mix(recipient: Fraction, source: Fraction, rate: Fraction) -> Fraction:
    """Deterministic two-source mixing control with a directed recipient."""
    if any(
        type(x) is not Fraction or not 0 <= x <= 1 for x in (recipient, source, rate)
    ):
        raise ValueError("mixing inputs must be exact unit interval fractions")
    return (1 - rate) * recipient + rate * source
