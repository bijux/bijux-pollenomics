"""Exact finite neutral-drift controls with a separately specified census."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import comb


@dataclass(frozen=True)
class Population:
    """Diploid effective population and census on one declared fixed area.

    The allele process is a neutral, closed Wright–Fisher population with no
    mutation or migration. Census enters only the stated density target; this
    is a conditional toy model, not a fitted population history.
    """

    effective_size: int
    census: int
    area: Fraction
    initial_derived: int

    def __post_init__(self) -> None:
        if (
            type(self.effective_size) is not int
            or not 1 <= self.effective_size <= 50
            or type(self.census) is not int
            or self.census < self.effective_size
            or not isinstance(self.area, Fraction)
            or self.area <= 0
            or type(self.initial_derived) is not int
            or not 0 <= self.initial_derived <= 2 * self.effective_size
        ):
            raise ValueError(
                "invalid effective size, census, area or initial allele count"
            )

    @property
    def density(self) -> Fraction:
        """Return census individuals per declared area unit."""
        return self.census / self.area


def next_generation_sample_law(
    population: Population, sample_size: int
) -> tuple[Fraction, ...]:
    """Distribution of derived copies in one random sample after one generation.

    The next effective population has binomial allele count with probability
    initial_derived/(2 Ne). Sample copies are drawn without replacement from
    that effective population. The complete finite sampling distribution is
    returned, including zero-probability outcomes.
    """
    total = 2 * population.effective_size
    if type(sample_size) is not int or not 1 <= sample_size <= total:
        raise ValueError(
            "sample size must be an integer within the gene-copy population"
        )
    p = Fraction(population.initial_derived, total)
    result = []
    for observed in range(sample_size + 1):
        probability = Fraction(0)
        for derived in range(total + 1):
            if observed > derived or sample_size - observed > total - derived:
                continue
            transition = (
                comb(total, derived) * p**derived * (1 - p) ** (total - derived)
            )
            conditional = Fraction(
                comb(derived, observed) * comb(total - derived, sample_size - observed),
                comb(total, sample_size),
            )
            probability += transition * conditional
        result.append(probability)
    return tuple(result)


def census_candidates(
    populations: tuple[Population, ...], *, lower: int, upper: int
) -> tuple[Population, ...]:
    """Filter finite candidate histories by independently supplied census bounds."""
    if type(lower) is not int or type(upper) is not int or lower < 1 or lower > upper:
        raise ValueError("census bounds must be ordered positive integers")
    if any(not isinstance(population, Population) for population in populations):
        raise ValueError("candidates must be declared population models")
    return tuple(p for p in populations if lower <= p.census <= upper)
