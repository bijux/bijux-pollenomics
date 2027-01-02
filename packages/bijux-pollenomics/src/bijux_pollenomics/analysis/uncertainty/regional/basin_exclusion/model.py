"""Bound a fixed target across declared joint states and basin exclusions.

The caller owns the physical-basin assignment, observation bands and entire
joint model family. The algorithm does not qualify these assumptions.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import comb
from typing import Literal


@dataclass(frozen=True, slots=True)
class Observation:
    """One bounded observation assigned to a declared physical basin."""

    identity: str
    basin: str
    lower: Fraction
    upper: Fraction


@dataclass(frozen=True, slots=True)
class State:
    """One complete joint scientific state and its fixed national target."""

    identity: str
    chronology: str
    calibration: str
    geometry: str
    before: Fraction
    after: Fraction
    predictions: tuple[tuple[str, Fraction], ...]
    target_cells: tuple[tuple[str, Fraction, Fraction, Fraction], ...]


@dataclass(frozen=True, slots=True)
class ExclusionResult:
    """One exclusion set, its compatible states and attained minimum change."""

    excluded: tuple[str, ...]
    status: Literal["supported", "conflict", "no_retained_evidence"]
    compatible: tuple[str, ...]
    minimum: Fraction | None
    witness: str | None


@dataclass(frozen=True, slots=True)
class Certificate:
    """Complete exclusion table and its conditional global lower bound."""

    status: Literal["bounded", "conflict", "unresolved"]
    max_excluded: int
    subset_count: int
    candidate_pairs: int
    results: tuple[ExclusionResult, ...]
    minimum: Fraction | None
    witness_excluded: tuple[str, ...] | None
    witness_state: str | None


def _name(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _unit(value: object) -> bool:
    return type(value) is Fraction and 0 <= value <= 1


def _validate(
    observations: tuple[Observation, ...], states: tuple[State, ...], k: int
) -> None:
    if type(k) is not int or k < 0 or not observations or not states:
        raise ValueError("nonempty evidence and states with nonnegative k are required")
    if any(type(item) is not Observation for item in observations) or any(
        type(item) is not State for item in states
    ):
        raise ValueError("typed observations and joint states are required")
    ids = [row.identity for row in observations]
    state_ids = [row.identity for row in states]
    if (
        any(not _name(x) for x in ids + state_ids)
        or len(set(ids)) != len(ids)
        or len(set(state_ids)) != len(state_ids)
    ):
        raise ValueError("observation and state identities must be distinct")
    if any(
        not _name(row.basin)
        or not _unit(row.lower)
        or not _unit(row.upper)
        or row.lower > row.upper
        for row in observations
    ):
        raise ValueError("a source observation owner or unit interval is invalid")
    support: tuple[tuple[str, Fraction], ...] | None = None
    for state in states:
        if (
            any(
                not _name(x)
                for x in (state.chronology, state.calibration, state.geometry)
            )
            or not _unit(state.before)
            or not _unit(state.after)
        ):
            raise ValueError("a joint-state identity or fixed target is invalid")
        if (
            type(state.target_cells) is not tuple
            or not state.target_cells
            or any(
                type(cell) is not tuple or len(cell) != 4 for cell in state.target_cells
            )
        ):
            raise ValueError("fixed target cells must be complete")
        cells = state.target_cells
        if any(
            not _name(name)
            or type(area) is not Fraction
            or area <= 0
            or not _unit(before)
            or not _unit(after)
            for name, area, before, after in cells
        ) or len({cell[0] for cell in cells}) != len(cells):
            raise ValueError("fixed target cells have invalid area or cover")
        current_support = tuple(sorted((name, area) for name, area, _, _ in cells))
        if support is not None and current_support != support:
            raise ValueError("joint states must share fixed target support")
        support = current_support
        total = sum((area for _, area, _, _ in cells), Fraction(0))
        if (
            sum((area * before for _, area, before, _ in cells), Fraction(0)) / total
            != state.before
            or sum((area * after for _, area, _, after in cells), Fraction(0)) / total
            != state.after
        ):
            raise ValueError("fixed target means disagree with cell cover")
        if type(state.predictions) is not tuple or any(
            type(row) is not tuple or len(row) != 2 for row in state.predictions
        ):
            raise ValueError("state predictions must be named exact pairs")
        labels = [row[0] for row in state.predictions]
        if (
            any(not _name(x) for x in labels)
            or len(labels) != len(set(labels))
            or set(labels) != set(ids)
            or any(not _unit(value) for _, value in state.predictions)
        ):
            raise ValueError(
                "every state must own exactly the complete observation axis"
            )


def assess(
    observations: tuple[Observation, ...], states: tuple[State, ...], k: int
) -> Certificate:
    """Enumerate all exclusions up to k, refusing missing evidence as zero.

    Every target is fixed within a whole joint state as exclusions change.
    Excluding a basin removes all its records. If any allowed exclusion removes
    all evidence, the global outcome is unresolved, even if other rows have
    attained conditional minima. An empty feasible family is model conflict.
    """
    _validate(observations, states, k)
    basins = tuple(sorted({item.basin for item in observations}))
    subset_count = sum(
        comb(len(basins), size) for size in range(min(k, len(basins)) + 1)
    )
    if subset_count * len(states) > 1_000_000:
        raise ValueError("finite exclusion universe exceeds the exact limit")
    subsets = tuple(
        group
        for size in range(min(k, len(basins)) + 1)
        for group in combinations(basins, size)
    )
    rows: list[ExclusionResult] = []
    for subset in subsets:
        retained = [item for item in observations if item.basin not in subset]
        if not retained:
            rows.append(ExclusionResult(subset, "no_retained_evidence", (), None, None))
            continue
        valid = tuple(
            sorted(
                state.identity
                for state in states
                if all(
                    item.lower <= dict(state.predictions)[item.identity] <= item.upper
                    for item in retained
                )
            )
        )
        if not valid:
            rows.append(ExclusionResult(subset, "conflict", (), None, None))
            continue
        ranked = sorted(
            (state.after - state.before, state.identity)
            for state in states
            if state.identity in valid
        )
        rows.append(
            ExclusionResult(subset, "supported", valid, ranked[0][0], ranked[0][1])
        )
    bounded = [row for row in rows if row.minimum is not None]
    if any(row.status == "no_retained_evidence" for row in rows):
        status: Literal["bounded", "conflict", "unresolved"] = "unresolved"
    else:
        status = "bounded" if bounded else "conflict"
    ranked_bounds = [
        (row.minimum, row.excluded, row.witness)
        for row in rows
        if row.minimum is not None and row.witness is not None
    ]
    best = min(ranked_bounds) if ranked_bounds and status == "bounded" else None
    return Certificate(
        status,
        k,
        len(subsets),
        len(subsets) * len(states),
        tuple(rows),
        None if best is None else best[0],
        None if best is None else best[1],
        None if best is None else best[2],
    )
