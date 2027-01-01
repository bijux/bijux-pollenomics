"""Exact finite conversion schedules with labor and directed-flow limits."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import prod


@dataclass(frozen=True, slots=True)
class Cell:
    """One indivisible cell and its stated per-period production assumptions."""

    area: Fraction
    conversion_labor: Fraction
    maintenance_labor: Fraction
    production: Fraction
    initially_cultivated: bool = False


@dataclass(frozen=True, slots=True)
class CapacityWitness:
    """Complete period states with newly converted and gross inflow areas."""

    history: tuple[tuple[bool, ...], ...]
    newly_cultivated: Fraction
    gross_inflow: Fraction


@dataclass(frozen=True, slots=True)
class CapacityResult:
    """An attained global upper bound over the complete finite family."""

    upper: Fraction
    witness: CapacityWitness
    feasible_count: int


def maximum_newly_cultivated(
    cells: tuple[Cell, ...],
    labor: tuple[Fraction, ...],
    demand: tuple[Fraction, ...],
    imports: tuple[Fraction, ...],
    *,
    flow_capacity: tuple[Fraction, ...],
    competing_flow: tuple[Fraction, ...],
    durations: tuple[Fraction, ...],
    patterns: tuple[tuple[tuple[bool, ...], ...], ...] | None = None,
    max_histories: int = 1_000_000,
) -> CapacityResult | None:
    """Certify a maximum, or None if the stated finite model is infeasible.

    Period labor is a renewable flow budget, not a population count. A false to
    true transition consumes conversion labor; every cultivated period consumes
    maintenance labor. Gross directed inflows share interval capacity with the
    declared competing flow and must not exceed rate times interval duration.
    A cell converted again contributes again to gross inflow but at most once to
    the initially uncultivated area. The supplied production and demand refer
    to the complete interval, not an inferred historical harvest.
    """
    n, t = len(cells), len(labor)
    if not n or not t or type(max_histories) is not int or max_histories < 1:
        raise ValueError("a nonempty finite model and positive search cap are required")
    for c in cells:
        if (
            type(c.initially_cultivated) is not bool
            or type(c.area) is not Fraction
            or c.area <= 0
            or any(
                type(x) is not Fraction or x < 0
                for x in (c.conversion_labor, c.maintenance_labor, c.production)
            )
        ):
            raise ValueError(
                "cell areas must be positive; costs and production nonnegative"
            )
    series = (labor, demand, imports, flow_capacity, competing_flow, durations)
    if any(
        len(s) != t or any(type(x) is not Fraction or x < 0 for x in s) for s in series
    ) or any(x == 0 for x in durations):
        raise ValueError(
            "each interval requires nonnegative rational inputs and positive duration"
        )
    if patterns is None:
        if n * t >= max_histories.bit_length() or (1 << (n * t)) > max_histories:
            raise ValueError("search cap would prevent an exact certificate")
        all_patterns = tuple(product((False, True), repeat=t))
        patterns = (all_patterns,) * n
    if len(patterns) != n or any(
        not p
        or any(
            type(path) is not tuple
            or len(path) != t
            or any(type(v) is not bool for v in path)
            for path in p
        )
        or len(set(p)) != len(p)
        for p in patterns
    ):
        raise ValueError("each cell requires distinct complete Boolean histories")
    if prod(map(len, patterns)) > max_histories:
        raise ValueError("search cap would prevent an exact certificate")
    candidates: list[CapacityWitness] = []
    for paths in product(*patterns):
        previous = tuple(c.initially_cultivated for c in cells)
        gross = Fraction()
        for year in range(t):
            state = tuple(path[year] for path in paths)
            converted = tuple(
                now and not was for now, was in zip(state, previous, strict=True)
            )
            inflow = sum(
                (c.area for c, yes in zip(cells, converted, strict=True) if yes),
                Fraction(),
            )
            used = sum(
                (
                    c.conversion_labor
                    for c, yes in zip(cells, converted, strict=True)
                    if yes
                ),
                Fraction(),
            ) + sum(
                (
                    c.maintenance_labor
                    for c, yes in zip(cells, state, strict=True)
                    if yes
                ),
                Fraction(),
            )
            output = imports[year] + sum(
                (c.production for c, yes in zip(cells, state, strict=True) if yes),
                Fraction(),
            )
            if (
                used > labor[year]
                or output < demand[year]
                or inflow + competing_flow[year] > flow_capacity[year] * durations[year]
            ):
                break
            gross += inflow
            previous = state
        else:
            new_area = sum(
                (
                    c.area
                    for c, path in zip(cells, paths, strict=True)
                    if not c.initially_cultivated and any(path)
                ),
                Fraction(),
            )
            history = tuple(tuple(p[k] for p in paths) for k in range(t))
            candidates.append(CapacityWitness(history, new_area, gross))
    if not candidates:
        return None
    winner = max(candidates, key=lambda x: x.newly_cultivated)
    return CapacityResult(winner.newly_cultivated, winner, len(candidates))
