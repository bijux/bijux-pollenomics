"""Exact bounded-weight and conditional source-envelope scenarios."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from bijux_pollenomics_dev.source_completion.nordic_joint_cover import Cell, solve

from .face import Weights


@dataclass(frozen=True)
class WeightBound:
    """Closed declared weight bounds attached to one represented source cell."""

    identity: str
    lower: Fraction
    upper: Fraction


@dataclass(frozen=True)
class BoundedOptimum:
    """A feasible exact source-weighted minimax optimum and its witness."""

    cells: tuple[Cell, ...]
    shortfall: Fraction
    weights: Weights
    bounds: tuple[WeightBound, ...]


def _linear_solution(
    rows: list[list[Fraction]], rhs: list[Fraction]
) -> tuple[Fraction, ...] | None:
    n = len(rows)
    a = [row[:] + [value] for row, value in zip(rows, rhs, strict=True)]
    for column in range(n):
        pivot = next((r for r in range(column, n) if a[r][column]), None)
        if pivot is None:
            return None
        a[column], a[pivot] = a[pivot], a[column]
        scale = a[column][column]
        a[column] = [value / scale for value in a[column]]
        for row in range(n):
            if row != column:
                factor = a[row][column]
                a[row] = [
                    value - factor * reference
                    for value, reference in zip(a[row], a[column], strict=True)
                ]
    return tuple(row[-1] for row in a)


def bounded_optimum(
    cells: tuple[Cell, ...], bounds: tuple[WeightBound, ...]
) -> BoundedOptimum:
    """Find a global exact optimum with at most four nonzero-support cells.

    Vertices of the represented linear program are enumerated, including
    degenerate active constraints. This certifies only the declared box, not
    source values, an empirical spatial distribution, or a preference policy.
    """
    if type(cells) is not tuple or not 1 <= len(cells) <= 32:
        raise ValueError("Bounded-weight scenario requires one to 32 cells")
    baseline = solve(cells)
    if (
        type(bounds) is not tuple
        or len(bounds) != len(cells)
        or any(type(b) is not WeightBound for b in bounds)
    ):
        raise ValueError("Require one typed bound for each source cell")
    by_id = {bound.identity: bound for bound in bounds}
    ids = tuple(cell.identity for cell in cells)
    if len(by_id) != len(bounds) or set(by_id) != set(ids):
        raise ValueError("Bound identities do not match source cells")
    ordered = tuple(by_id[identity] for identity in ids)
    if any(
        type(b.lower) is not Fraction
        or type(b.upper) is not Fraction
        or not 0 <= b.lower <= b.upper <= 1
        or max(b.lower.denominator.bit_length(), b.upper.denominator.bit_length()) > 64
        for b in ordered
    ):
        raise ValueError("Weight bounds must be closed exact fractions in [0,1]")
    if (
        sum((b.lower for b in ordered), Fraction()) > 1
        or sum((b.upper for b in ordered), Fraction()) < 1
    ):
        raise ValueError("No weight vector satisfies the declared bounds")
    active = tuple(
        (cell, bound)
        for cell, bound in zip(cells, ordered, strict=True)
        if bound.upper > 0
    )
    if not 1 <= len(active) <= 4:
        raise ValueError("At most four cells may have positive permitted weight")
    active_cells = tuple(cell for cell, _ in active)
    active_bounds = tuple(bound for _, bound in active)
    active_ids = tuple(cell.identity for cell in active_cells)
    n = len(active)
    inequalities: list[tuple[list[Fraction], Fraction]] = []
    for index, bound in enumerate(active_bounds):
        low = [Fraction()] * (n + 1)
        high = [Fraction()] * (n + 1)
        low[index], high[index] = Fraction(-1), Fraction(1)
        inequalities.extend(((low, -bound.lower), (high, bound.upper)))
    inequalities.append(
        (
            [baseline.maximum_ol - cell.open_land for cell in active_cells]
            + [Fraction(-1)],
            Fraction(),
        )
    )
    inequalities.append(
        (
            [baseline.maximum_al - cell.agriculture for cell in active_cells]
            + [Fraction(-1)],
            Fraction(),
        )
    )
    candidates = []
    for chosen in combinations(inequalities, n):
        point = _linear_solution(
            [[Fraction(1)] * n + [Fraction()]] + [row for row, _ in chosen],
            [Fraction(1)] + [rhs for _, rhs in chosen],
        )
        if point is None or any(
            sum(
                (
                    coefficient * value
                    for coefficient, value in zip(row, point, strict=True)
                ),
                Fraction(),
            )
            > rhs
            for row, rhs in inequalities
        ):
            continue
        candidates.append(
            (
                point[-1],
                tuple(
                    (identity, weight)
                    for identity, weight in zip(active_ids, point[:-1], strict=True)
                    if weight
                ),
            )
        )
    if not candidates:
        raise ValueError("No bounded feasible vertex was found")
    value, weights = min(candidates)
    return BoundedOptimum(cells, value, weights, ordered)


def envelope_shortfall_bounds(
    shortfall: Fraction, epsilon: Fraction
) -> tuple[Fraction, Fraction]:
    """Bound a minimax optimum when each paired source coordinate moves by ε.

    The perturbed modeled values must still obey the caller's valid source domain;
    the envelope does not establish uncertainty, attainment or source accuracy.
    """
    if (
        type(shortfall) is not Fraction
        or not 0 <= shortfall <= 100
        or type(epsilon) is not Fraction
        or not 0 <= epsilon <= 100
    ):
        raise ValueError("Require bounded nonnegative exact envelope inputs")
    return max(Fraction(), shortfall - 2 * epsilon), min(
        Fraction(100), shortfall + 2 * epsilon
    )
