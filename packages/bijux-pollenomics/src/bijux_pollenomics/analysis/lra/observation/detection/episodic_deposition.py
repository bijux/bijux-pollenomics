"""Exact finite pollen-deposition laws and slice-design separation."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import comb


@dataclass(frozen=True, slots=True)
class Scenario:
    """One jointly admitted time-bin deposition vector and its probability."""

    mass: Fraction
    deposition: tuple[Fraction, ...]


def observed_law(
    scenarios: tuple[Scenario, ...],
    mixing: tuple[tuple[Fraction, ...], ...],
    slices: tuple[int, ...],
) -> dict[tuple[Fraction, ...], Fraction]:
    """Push the complete finite law through the specified mixed slice operator."""
    if not scenarios or not mixing or not mixing[0] or not slices:
        raise ValueError("A nonempty law, operator and slice design are required")
    width = len(mixing[0])
    if (
        any(
            len(row) != width or any(type(x) is not Fraction or x < 0 for x in row)
            for row in mixing
        )
        or any(
            len(s.deposition) != width
            or type(s.mass) is not Fraction
            or s.mass < 0
            or any(type(x) is not Fraction or x < 0 for x in s.deposition)
            for s in scenarios
        )
        or sum((s.mass for s in scenarios), Fraction()) != 1
        or len(set(slices)) != len(slices)
        or any(type(i) is not int or not 0 <= i < len(mixing) for i in slices)
    ):
        raise ValueError("Invalid finite deposition law, mixing operator or slices")
    result: dict[tuple[Fraction, ...], Fraction] = {}
    for scenario in scenarios:
        observation = tuple(
            sum(
                (a * x for a, x in zip(mixing[i], scenario.deposition, strict=True)),
                Fraction(),
            )
            for i in slices
        )
        result[observation] = result.get(observation, Fraction()) + scenario.mass
    return {key: mass for key, mass in result.items() if mass}


def total_variation(
    first: dict[tuple[Fraction, ...], Fraction],
    second: dict[tuple[Fraction, ...], Fraction],
) -> Fraction:
    """Compute exact total variation between two normalized finite laws."""
    if (
        not first
        or not second
        or any(
            type(x) is not Fraction or x < 0
            for law in (first, second)
            for x in law.values()
        )
        or any(sum(law.values(), Fraction()) != 1 for law in (first, second))
    ):
        raise ValueError("Probability laws must be finite, nonnegative and normalized")
    return (
        sum(
            (
                abs(first.get(x, Fraction()) - second.get(x, Fraction()))
                for x in first.keys() | second.keys()
            ),
            Fraction(),
        )
        / 2
    )


def optimal_slices(
    baseline: tuple[Scenario, ...],
    alternatives: tuple[tuple[Scenario, ...], ...],
    mixing: tuple[tuple[Fraction, ...], ...],
    budget: int,
) -> tuple[Fraction, tuple[tuple[int, ...], ...]]:
    """Maximize worst-case total variation over every exact-budget design."""
    if not alternatives or type(budget) is not int or not 1 <= budget <= len(mixing):
        raise ValueError(
            "Nonempty alternatives and a feasible positive budget are required"
        )
    if comb(len(mixing), budget) > 100_000:
        raise ValueError("The exhaustive design exceeds the resource limit")
    scored = []
    for design in combinations(range(len(mixing)), budget):
        null = observed_law(baseline, mixing, design)
        worst = min(
            total_variation(null, observed_law(alt, mixing, design))
            for alt in alternatives
        )
        scored.append((worst, design))
    best = max(score for score, _ in scored)
    return best, tuple(design for score, design in scored if score == best)
