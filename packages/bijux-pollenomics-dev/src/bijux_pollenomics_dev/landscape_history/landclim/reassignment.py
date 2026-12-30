"""Attainable within-grid reassignment bounds for matched LandClim margins."""

from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import TypedDict

from .aggregation import cell_area_km2
from .classification import GROUPS, TAXA
from .inputs import WINDOWS, load_cells
from .paired_source_evidence import GRIDS, build_evidence
from .source_correspondence import reconcile_published_cells
from .temporal_trajectory import _profile

Matrix = tuple[tuple[Fraction, ...], ...]
Margin = dict[str, Fraction]
_Node = tuple[bool, int]


@dataclass(frozen=True, slots=True)
class CouplingBounds:
    """Both endpoint witnesses and the exact fraction changing category."""

    axis: tuple[str, ...]
    minimum_change: Fraction
    maximum_change: Fraction
    least_change: Matrix
    most_change: Matrix


class PairedReassignment(TypedDict):
    """Label the represented grid weights and two attained endpoints."""

    older_window: tuple[int, int]
    younger_window: tuple[int, int]
    weights_km2: dict[str, Fraction]
    cells: dict[str, CouplingBounds]
    minimum_changed: Fraction
    maximum_changed: Fraction


def _complete(
    earlier: tuple[Fraction, ...],
    later: tuple[Fraction, ...],
    diagonal: tuple[Fraction, ...],
) -> Matrix:
    """Complete a fixed diagonal by augmenting paths in the off-diagonal graph."""
    size = len(diagonal)
    flow = [[Fraction() for _ in diagonal] for _ in diagonal]
    for i, value in enumerate(diagonal):
        flow[i][i] = value
    remaining_rows = [x - d for x, d in zip(earlier, diagonal, strict=True)]
    remaining_columns = [y - d for y, d in zip(later, diagonal, strict=True)]
    for source in range(size):
        while remaining_rows[source] > 0:
            start = (True, source)
            queue = deque([start])
            parent: dict[_Node, _Node | None] = {start: None}
            end: _Node | None = None
            while queue:
                node = queue.popleft()
                is_row, k = node
                if not is_row and remaining_columns[k] > 0:
                    end = node
                    break
                for nxt in range(size):
                    neighbor = (not is_row, nxt)
                    if (
                        nxt != k
                        and neighbor not in parent
                        and (is_row or flow[nxt][k] > 0)
                    ):
                        parent[neighbor] = node
                        queue.append(neighbor)
            if end is None:
                raise ValueError("No feasible coupling for the labelled margins")
            path = [end]
            previous = parent[end]
            while previous is not None:
                path.append(previous)
                previous = parent[previous]
            delta = min(
                remaining_rows[source],
                remaining_columns[end[1]],
                *(
                    flow[to[1]][frm[1]]
                    for frm, to in zip(path[1:], path[:-1], strict=True)
                    if not frm[0]
                ),
            )
            for frm, to in zip(path[1:], path[:-1], strict=True):
                if frm[0]:
                    flow[frm[1]][to[1]] += delta
                else:
                    flow[to[1]][frm[1]] -= delta
            remaining_rows[source] -= delta
            remaining_columns[end[1]] -= delta
    return tuple(tuple(row) for row in flow)


def _check(
    matrix: Matrix, earlier: tuple[Fraction, ...], later: tuple[Fraction, ...]
) -> Fraction:
    if (
        any(x < 0 for row in matrix for x in row)
        or tuple(map(sum, matrix)) != earlier
        or tuple(map(sum, zip(*matrix, strict=True))) != later
    ):
        raise ValueError("Coupling does not preserve its labelled margins")
    return 1 - sum((row[i] for i, row in enumerate(matrix)), Fraction())


def coupling_bounds(earlier: Margin, later: Margin) -> CouplingBounds:
    """Bound change using the full ordered category partition.

    Each diagonal is at most min(p_i,q_i) and at least max(0,p_i+q_i-1).
    The upper diagonals leave disjoint row and column residual supports.
    For the lower diagonals, at most one category has p_i+q_i>1. After
    subtracting those mandatory diagonals each singleton row has enough
    off-diagonal column capacity. Two or more distinct rows together
    reach every column, so these capacity inequalities are sufficient.
    The returned matrices independently verify simultaneous attainability.
    """
    if (
        not earlier
        or tuple(earlier) != tuple(later)
        or any(type(name) is not str or not name for name in earlier)
        or any(
            type(v) is not Fraction or v < 0
            for v in (*earlier.values(), *later.values())
        )
        or sum(earlier.values()) != 1
        or sum(later.values()) != 1
    ):
        raise ValueError(
            "Expected the same ordered nonnegative unit-mass category partition"
        )
    p, q = tuple(earlier.values()), tuple(later.values())
    min_diagonal = tuple(max(Fraction(), x + y - 1) for x, y in zip(p, q, strict=True))
    max_diagonal = tuple(min(x, y) for x, y in zip(p, q, strict=True))
    minimum = _complete(p, q, max_diagonal)
    maximum = _complete(p, q, min_diagonal)
    return CouplingBounds(
        tuple(earlier),
        _check(minimum, p, q),
        _check(maximum, p, q),
        minimum,
        maximum,
    )


def replay_southern_pair(repository: Path) -> PairedReassignment:
    """Use one coupling per paired grid, then aggregate under represented areas."""
    evidence = build_evidence(repository)
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    if {cell.grid_id for cell in evidence.rows} != set(GRIDS):
        raise ValueError("Southern paired grid roster differs")
    young_window, old_window = WINDOWS[:2]
    lookup = {(row.grid_id, (row.younger_bp, row.older_bp)): row for row in cells}
    weights, paired = {}, {}
    for grid in GRIDS:
        older, younger = lookup[grid, old_window], lookup[grid, young_window]
        if (
            older.status != "eligible"
            or younger.status != "eligible"
            or (older.longitude, older.latitude)
            != (younger.longitude, younger.latitude)
        ):
            raise ValueError("Coupling requires a common admitted physical grid")
        weights[grid] = Fraction.from_float(cell_area_km2(older.latitude))
        margins = []
        for cell in (older, younger):
            vector, _ = _profile(cell)
            margins.append(
                {
                    key: sum((vector[TAXA.index(t)] for t in names), Fraction())
                    for key, names in GROUPS.items()
                }
            )
        before, after = margins
        paired[grid] = coupling_bounds(before, after)
    total = sum(weights.values(), Fraction())
    return {
        "older_window": old_window,
        "younger_window": young_window,
        "weights_km2": weights,
        "cells": paired,
        "minimum_changed": sum(
            (weights[g] * value.minimum_change for g, value in paired.items()),
            Fraction(),
        )
        / total,
        "maximum_changed": sum(
            (weights[g] * value.maximum_change for g, value in paired.items()),
            Fraction(),
        )
        / total,
    }
