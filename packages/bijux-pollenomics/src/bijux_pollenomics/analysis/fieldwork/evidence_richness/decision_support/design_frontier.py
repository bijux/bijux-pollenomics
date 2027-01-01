"""Finite budgeted design frontiers with declared, non-interchangeable losses."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .pareto import Attribute, Candidate, compare, utility


@dataclass(frozen=True)
class Design:
    """Source identity, cost and complete losses on the declared axes."""

    source_id: str
    cost: Fraction
    losses: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("design source identity must be nonempty")
        if type(self.cost) is not Fraction or self.cost < 0:
            raise ValueError("design cost must be a nonnegative exact fraction")
        if any(type(loss) is not Fraction or loss < 0 for loss in self.losses):
            raise ValueError("losses must be nonnegative exact fractions")


@dataclass(frozen=True)
class LossWeight:
    """Positive scalarization coefficient with its referenced loss unit."""

    value: Fraction
    per_unit: str

    def __post_init__(self) -> None:
        if (
            type(self.value) is not Fraction
            or self.value <= 0
            or not self.per_unit.strip()
        ):
            raise ValueError("loss weight requires a positive exact value and unit")


@dataclass(frozen=True)
class Frontier:
    """Feasible designs and all attained Pareto-minimal witnesses."""

    axes: tuple[Attribute, ...]
    feasible: tuple[Design, ...]
    excluded_by_cost: tuple[str, ...]
    nondominated: tuple[Design, ...]


def design_frontier(
    axes: tuple[Attribute, ...], designs: tuple[Design, ...], *, budget: Fraction
) -> Frontier:
    """Enumerate a declared finite budget region without assigning utility."""
    if not axes or any(axis.direction != "lower" for axis in axes):
        raise ValueError("loss axes must be nonempty and oriented lower")
    if len({axis.name for axis in axes}) != len(axes):
        raise ValueError("loss axes must have distinct names")
    if not designs or len({design.source_id for design in designs}) != len(designs):
        raise ValueError("design identities must be nonempty and unique")
    if any(len(design.losses) != len(axes) for design in designs):
        raise ValueError("every design must have a loss on each declared axis")
    if type(budget) is not Fraction or budget < 0:
        raise ValueError("budget must be a nonnegative exact fraction")
    feasible = tuple(design for design in designs if design.cost <= budget)
    excluded = tuple(design.source_id for design in designs if design.cost > budget)
    nondominated = []
    for target in feasible:
        target_candidate = Candidate(target.source_id, target.losses)
        if not any(
            compare(axes, Candidate(other.source_id, other.losses), target_candidate)
            == "dominates"
            for other in feasible
            if other.source_id != target.source_id
        ):
            nondominated.append(target)
    return Frontier(axes, feasible, excluded, tuple(nondominated))


def weighted_minima(
    frontier: Frontier, *, weights: tuple[LossWeight, ...]
) -> tuple[Design, ...]:
    """Return all minima for a declared positive inverse-unit scaling scenario."""
    if not frontier.feasible:
        raise ValueError("no feasible designs for the stated budget")
    if len(weights) != len(frontier.axes) or any(
        not isinstance(weight, LossWeight) or weight.per_unit != axis.unit
        for axis, weight in zip(frontier.axes, weights, strict=False)
    ):
        raise ValueError("each loss axis requires an explicit matching unit scaling")
    coefficients = tuple(weight.value for weight in weights)
    values = tuple(
        utility(frontier.axes, Candidate(design.source_id, design.losses), coefficients)
        for design in frontier.feasible
    )
    best = max(values)  # utility negates every lower-is-better loss.
    return tuple(
        design
        for design, value in zip(frontier.feasible, values, strict=True)
        if value == best
    )
