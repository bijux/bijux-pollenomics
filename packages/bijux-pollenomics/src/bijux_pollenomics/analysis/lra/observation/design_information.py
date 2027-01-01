"""Certified finite design ordering for deterministic binary observations."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class BinaryDesign:
    """Declared binary readout, probability of one, and nonnegative cost."""

    name: str
    probability_one: Fraction
    cost: Fraction


def optimal_binary_designs(
    designs: tuple[BinaryDesign, ...], budget: Fraction
) -> tuple[str, ...]:
    """Return all budget-feasible maximizers of information in the full state.

    For a deterministic binary readout, I(state;readout)=H(readout).
    Binary entropy is strictly increasing on [0,1/2] and symmetric, so
    exact ordering requires no floating logarithm or numerical integration.
    """
    if not isinstance(budget, Fraction) or budget < 0:
        raise ValueError("Budget must be a nonnegative exact fraction")
    if not designs or len({d.name for d in designs}) != len(designs):
        raise ValueError("Designs must have distinct identities")
    if any(
        not d.name
        or not isinstance(d.probability_one, Fraction)
        or not 0 <= d.probability_one <= 1
        or not isinstance(d.cost, Fraction)
        or d.cost < 0
        for d in designs
    ):
        raise ValueError("Each design needs a probability and a nonnegative exact cost")
    feasible = tuple(d for d in designs if d.cost <= budget)
    if not feasible:
        raise ValueError("No admissible design fits the budget")
    best = max(min(d.probability_one, 1 - d.probability_one) for d in feasible)
    return tuple(
        d.name
        for d in feasible
        if min(d.probability_one, 1 - d.probability_one) == best
    )
