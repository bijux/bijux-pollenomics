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


def sample_law_at_generation(
    population: Population, sample_size: int, generation: int
) -> tuple[Fraction, ...]:
    """Return an exact sample law at a bounded generation of neutral drift."""
    total = 2 * population.effective_size
    if type(sample_size) is not int or not 1 <= sample_size <= total:
        raise ValueError(
            "sample size must be an integer within the gene-copy population"
        )
    if type(generation) is not int or not 0 <= generation <= 10:
        raise ValueError("generation must be an integer between zero and ten")
    states = [Fraction(0)] * (total + 1)
    states[population.initial_derived] = Fraction(1)
    for _ in range(generation):
        next_states = [Fraction(0)] * (total + 1)
        for count, mass in enumerate(states):
            frequency = Fraction(count, total)
            for next_count in range(total + 1):
                next_states[next_count] += (
                    mass
                    * comb(total, next_count)
                    * frequency**next_count
                    * (1 - frequency) ** (total - next_count)
                )
        states = next_states
    result = [Fraction(0)] * (sample_size + 1)
    for count, mass in enumerate(states):
        for observed in range(sample_size + 1):
            if observed <= count and sample_size - observed <= total - count:
                result[observed] += mass * Fraction(
                    comb(count, observed) * comb(total - count, sample_size - observed),
                    comb(total, sample_size),
                )
    return tuple(result)


def joint_replicate_law(
    population: Population,
    sample_size: int,
    times: tuple[tuple[int, int, Fraction], ...],
) -> tuple[tuple[Fraction, ...], ...]:
    """Joint sample law for independent replicate populations and shared times.

    ``times`` is the complete joint distribution of the two generation
    indices. Genetic processes are independent conditional on those times;
    the dates need not be independent. This is not a same-population serial
    sampling model, whose dependence requires a separate calculation.
    """
    if (
        not times
        or any(
            type(t1) is not int
            or type(t2) is not int
            or not 0 <= t1 <= 10
            or not 0 <= t2 <= 10
            or not isinstance(weight, Fraction)
            or weight < 0
            for t1, t2, weight in times
        )
        or sum((w for _, _, w in times), Fraction(0)) != 1
    ):
        raise ValueError(
            "joint sampling times must be bounded with exact total mass one"
        )
    if (
        type(sample_size) is not int
        or not 1 <= sample_size <= 2 * population.effective_size
    ):
        raise ValueError(
            "sample size must be an integer within the gene-copy population"
        )
    result = [[Fraction(0)] * (sample_size + 1) for _ in range(sample_size + 1)]
    for t1, t2, weight in times:
        first = sample_law_at_generation(population, sample_size, t1)
        second = sample_law_at_generation(population, sample_size, t2)
        for i, left in enumerate(first):
            for j, right in enumerate(second):
                result[i][j] += weight * left * right
    return tuple(tuple(row) for row in result)


def total_variation(
    first: tuple[tuple[Fraction, ...], ...], second: tuple[tuple[Fraction, ...], ...]
) -> Fraction:
    """Exact total variation between nonempty finite probability arrays."""
    if (
        not first
        or not first[0]
        or len(first) != len(second)
        or any(
            len(a) != len(first[0]) or len(b) != len(first[0])
            for a, b in zip(first, second, strict=True)
        )
    ):
        raise ValueError("probability arrays must share nonempty axes")
    if any(
        not isinstance(x, Fraction) or x < 0
        for matrix in (first, second)
        for row in matrix
        for x in row
    ):
        raise ValueError("probabilities must be nonnegative exact fractions")
    if any(
        sum((x for row in matrix for x in row), Fraction(0)) != 1
        for matrix in (first, second)
    ):
        raise ValueError("each probability array must sum to one")
    return (
        sum(
            (
                abs(a - b)
                for row_a, row_b in zip(first, second, strict=True)
                for a, b in zip(row_a, row_b, strict=True)
            ),
            Fraction(0),
        )
        / 2
    )
