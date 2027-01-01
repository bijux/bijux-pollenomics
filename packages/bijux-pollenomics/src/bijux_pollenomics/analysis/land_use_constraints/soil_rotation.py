"""Enumerate finite soil recovery and land conversion schedules exactly."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product


@dataclass(frozen=True, slots=True)
class Cell:
    """One equal-area soil unit with an initial state and ownership status."""

    state: int
    active: bool


@dataclass(frozen=True, slots=True)
class Plan:
    """A complete schedule; actions are inactive, fallow or cultivated."""

    actions: tuple[tuple[str, ...], ...]
    converted: int
    fallow_years: int


def feasible_plans(
    cells: tuple[Cell, ...],
    *,
    depletion: int,
    recovery: int,
    max_state: int,
    yield_by_state: tuple[Fraction, ...],
    targets: tuple[Fraction, ...],
    imports: tuple[Fraction, ...],
    max_expansions: int = 100_000,
) -> tuple[Plan, ...]:
    """Enumerate every finite plan satisfying the declared annual targets.

    A cell can be activated once; conversion and cultivation can coincide.
    Cultivation decreases state by depletion, fallow increases it by recovery,
    and states outside [0, max_state] are infeasible. Inactive cells do not
    evolve. A hard enumeration cap refuses an incomplete search.
    """
    if (
        not cells
        or not targets
        or len(imports) != len(targets)
        or any(type(v) is not int or v < 0 for v in (depletion, recovery, max_state))
        or type(max_expansions) is not int
        or max_expansions < 1
        or len(yield_by_state) != max_state + 1
        or any(
            type(x) is not Fraction or x < 0
            for x in (*yield_by_state, *targets, *imports)
        )
        or any(
            type(c.state) is not int
            or not 0 <= c.state <= max_state
            or type(c.active) is not bool
            for c in cells
        )
    ):
        raise ValueError("A finite nonnegative soil and production model is required")
    plans: list[Plan] = []
    expansions = 0

    def visit(
        current: tuple[Cell, ...],
        history: tuple[tuple[str, ...], ...],
        converted: int,
        fallow: int,
    ) -> None:
        nonlocal expansions
        if len(history) == len(targets):
            plans.append(Plan(history, converted, fallow))
            return
        choices = tuple(
            ("fallow", "cultivate") if c.active else ("inactive", "fallow", "cultivate")
            for c in current
        )
        for actions in product(*choices):
            expansions += 1
            if expansions > max_expansions:
                raise ValueError(
                    "Enumeration cap reached before a complete certificate"
                )
            harvest = imports[len(history)]
            next_cells = []
            new_conversions = 0
            new_fallow = 0
            for cell, action in zip(current, actions, strict=True):
                if action == "inactive":
                    next_cells.append(cell)
                    continue
                new_conversions += not cell.active
                if action == "cultivate":
                    harvest += yield_by_state[cell.state]
                    next_state = cell.state - depletion
                else:
                    new_fallow += 1
                    next_state = cell.state + recovery
                if not 0 <= next_state <= max_state:
                    break
                next_cells.append(Cell(next_state, True))
            else:
                if harvest >= targets[len(history)]:
                    visit(
                        tuple(next_cells),
                        history + (actions,),
                        converted + new_conversions,
                        fallow + new_fallow,
                    )

    visit(cells, (), 0, 0)
    return tuple(plans)
