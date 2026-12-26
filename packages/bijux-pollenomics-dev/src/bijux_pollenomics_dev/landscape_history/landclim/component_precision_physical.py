"""Determine exact joint rounding feasibility within physical cover bounds."""

from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from typing import Any

from . import component_precision as precision

Vector = tuple[int, int, int, int]
Constraint = tuple[Vector, Fraction, bool]

# Coordinates are older OL, younger OL, older AL, younger AL.
VECTORS: tuple[Vector, ...] = (
    (1, 0, 0, 0),
    (0, 1, 0, 0),
    (0, 0, 1, 0),
    (0, 0, 0, 1),
    (-1, 1, 0, 0),
    (0, 0, -1, 1),
    (-1, 1, 1, -1),
)


def _dot(left: Vector, right: tuple[Fraction, ...]) -> Fraction:
    return sum((Fraction(a) * b for a, b in zip(left, right, strict=True)), Fraction())


@lru_cache(maxsize=None)
def _inverse(rows: tuple[Vector, ...]) -> tuple[tuple[Fraction, ...], ...] | None:
    matrix = [
        [Fraction(x) for x in row] + [Fraction(int(i == j)) for j in range(4)]
        for i, row in enumerate(rows)
    ]
    for col in range(4):
        pivot = next((row for row in range(col, 4) if matrix[row][col]), None)
        if pivot is None:
            return None
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        factor = matrix[col][col]
        matrix[col] = [value / factor for value in matrix[col]]
        for row in range(4):
            if row != col:
                factor = matrix[row][col]
                matrix[row] = [
                    x - factor * y
                    for x, y in zip(matrix[row], matrix[col], strict=True)
                ]
    return tuple(tuple(row[4:]) for row in matrix)


def _vertices(constraints: tuple[Constraint, ...]) -> set[tuple[Fraction, ...]]:
    vertices: set[tuple[Fraction, ...]] = set()
    for selected in combinations(constraints, 4):
        inverse = _inverse(tuple(item[0] for item in selected))
        if inverse is None:
            continue
        rhs = tuple(item[1] for item in selected)
        point = tuple(
            sum((a * b for a, b in zip(row, rhs, strict=True)), Fraction())
            for row in inverse
        )
        if all(_dot(vector, point) <= bound for vector, bound, _ in constraints):
            vertices.add(point)
    return vertices


def _strictly_feasible(
    vertices: set[tuple[Fraction, ...]], constraints: tuple[Constraint, ...]
) -> bool:
    return bool(vertices) and all(
        any(_dot(vector, point) < bound for point in vertices)
        for vector, bound, strict in constraints
        if strict
    )


def joint_physical_rounding(displays: dict[str, str]) -> dict[str, Any]:
    """Compute the exact projection and witness for half-open display intervals.

    A bounded rational polytope is the convex hull of its vertices. Strict
    upper display edges are attainable only when every strict inequality has
    slack somewhere on the selected face. Their vertex average supplies a
    common strict witness. Bounds concern display rounding, not source error.
    """
    if set(displays) != set(precision.FIELDS):
        raise ValueError("The paired comparison requires all seven display fields")
    bounds = {field: precision._interval(displays[field]) for field in precision.FIELDS}
    constraints_list: list[Constraint] = []
    for field, vector in zip(precision.FIELDS, VECTORS, strict=True):
        lower, upper = bounds[field]
        negative: Vector = (-vector[0], -vector[1], -vector[2], -vector[3])
        constraints_list.extend(((negative, -lower, False), (vector, upper, True)))
    constraints_list.extend(
        (
            ((0, 0, -1, 0), Fraction(), False),
            ((0, 0, 0, -1), Fraction(), False),
            ((1, 0, 0, 0), Fraction(100), False),
            ((0, 1, 0, 0), Fraction(100), False),
            ((-1, 0, 1, 0), Fraction(), False),
            ((0, -1, 0, 1), Fraction(), False),
        )
    )
    constraints = tuple(constraints_list)
    vertices = _vertices(constraints)
    if not _strictly_feasible(vertices, constraints):
        raise ValueError(
            "Displayed rounding intervals are jointly incompatible with physical cover"
        )
    objective = VECTORS[-1]
    lower = min(_dot(objective, point) for point in vertices)
    upper = max(_dot(objective, point) for point in vertices)
    low_face = {p for p in vertices if _dot(objective, p) == lower}
    high_face = {p for p in vertices if _dot(objective, p) == upper}
    ordered = sorted(vertices)
    witness_values = tuple(
        sum((point[i] for point in ordered), Fraction()) / len(ordered)
        for i in range(4)
    )
    values = tuple(_dot(vector, witness_values) for vector in VECTORS)
    witness = dict(zip(precision.FIELDS, values, strict=True))
    if any(
        precision._display(value) != displays[field] for field, value in witness.items()
    ):
        raise ValueError("Cannot construct a physical rounding witness")
    return {
        "display": displays,
        "intervals": {
            field: {"lower_inclusive": str(lo), "upper_exclusive": str(hi)}
            for field, (lo, hi) in bounds.items()
        },
        "feasible_residual_range": {
            "lower": str(lower),
            "lower_inclusive": _strictly_feasible(low_face, constraints),
            "upper": str(upper),
            "upper_inclusive": _strictly_feasible(high_face, constraints),
        },
        "witness": {field: str(value) for field, value in witness.items()},
        "method": "exact rational vertices of the physical half-open rounding polytope",
    }
