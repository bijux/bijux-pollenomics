"""Finite joint change bounds on one fixed national land frame."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Cell:
    """One cell's area and externally supplied period-specific cover bounds."""

    identity: str
    weight: Fraction
    before: tuple[Fraction, Fraction]
    after: tuple[Fraction, Fraction]


@dataclass(frozen=True)
class Scenario:
    """One complete, jointly admissible candidate cover history."""

    identity: str
    covers: tuple[tuple[Fraction, Fraction], ...]


@dataclass(frozen=True)
class Bound:
    """Attained change extrema and all corresponding candidate identities."""

    lower: Fraction
    upper: Fraction
    lower_witnesses: tuple[str, ...]
    upper_witnesses: tuple[str, ...]


def bounds(cells: tuple[Cell, ...], scenarios: tuple[Scenario, ...]) -> Bound | None:
    """Enumerate feasible joint histories on a fixed physical area frame.

    Intervals represent already-qualified constraints; [0,1] represents no
    cover restriction. None denotes no feasible scenario, not a zero change.
    Bounds are sharp only for the explicitly supplied complete candidate family.
    """
    if (
        not isinstance(cells, tuple)
        or not cells
        or any(not isinstance(c, Cell) for c in cells)
    ):
        raise ValueError("nonempty fixed frame required")
    names = tuple(c.identity for c in cells)
    if (
        any(type(x) is not str or not x or x != x.strip() for x in names)
        or len(set(names)) != len(names)
        or any(type(c.weight) is not Fraction or c.weight < 0 for c in cells)
        or sum((c.weight for c in cells), Fraction()) != 1
    ):
        raise ValueError(
            "unique cells with normalized nonnegative area weights required"
        )
    for cell in cells:
        for interval in (cell.before, cell.after):
            if (
                not isinstance(interval, tuple)
                or len(interval) != 2
                or any(type(x) is not Fraction for x in interval)
                or not 0 <= interval[0] <= interval[1] <= 1
            ):
                raise ValueError("each cover interval must be an ordered unit interval")
    if (
        not isinstance(scenarios, tuple)
        or not scenarios
        or any(not isinstance(s, Scenario) for s in scenarios)
    ):
        raise ValueError("nonempty explicit scenario family required")
    scenario_names: set[str] = set()
    feasible: list[tuple[str, Fraction]] = []
    for scenario in scenarios:
        if (
            type(scenario.identity) is not str
            or not scenario.identity
            or scenario.identity != scenario.identity.strip()
            or scenario.identity in scenario_names
            or not isinstance(scenario.covers, tuple)
            or len(scenario.covers) != len(cells)
            or any(
                not isinstance(pair, tuple)
                or len(pair) != 2
                or any(type(x) is not Fraction or not 0 <= x <= 1 for x in pair)
                for pair in scenario.covers
            )
        ):
            raise ValueError("unique named scenarios need one unit-cover pair per cell")
        scenario_names.add(scenario.identity)
        if all(
            cell.before[0] <= pair[0] <= cell.before[1]
            and cell.after[0] <= pair[1] <= cell.after[1]
            for cell, pair in zip(cells, scenario.covers, strict=True)
        ):
            change = sum(
                (
                    cell.weight * (pair[1] - pair[0])
                    for cell, pair in zip(cells, scenario.covers, strict=True)
                ),
                Fraction(),
            )
            feasible.append((scenario.identity, change))
    if not feasible:
        return None
    lower = min(change for _, change in feasible)
    upper = max(change for _, change in feasible)
    return Bound(
        lower,
        upper,
        tuple(n for n, v in feasible if v == lower),
        tuple(n for n, v in feasible if v == upper),
    )
