"""Exact finite controls for compositional source and receiver ambiguity."""

from fractions import Fraction

Q = Fraction
Vector = tuple[Q, ...]
Matrix = tuple[Vector, ...]


def normalized_source(matrix: Matrix, weights: Vector) -> Vector:
    """Normalize a declared nonnegative source matrix and source weights."""
    if (
        not isinstance(matrix, tuple)
        or not matrix
        or not isinstance(weights, tuple)
        or not weights
        or any(type(x) is not Q or x < 0 for x in weights)
        or any(
            not isinstance(row, tuple)
            or len(row) != len(weights)
            or any(type(x) is not Q or x < 0 for x in row)
            for row in matrix
        )
    ):
        raise ValueError("exact nonnegative matrix and aligned weights required")
    deposition = tuple(
        sum((a * w for a, w in zip(row, weights, strict=True)), Q()) for row in matrix
    )
    total = sum(deposition, Q())
    if total <= 0:
        raise ValueError("positive total deposition is required")
    return tuple(value / total for value in deposition)


def local_fraction_bounds(
    observation: Q,
    candidates: tuple[tuple[Q, Q, Q], ...],
    threshold: Q,
) -> tuple[Q, Q, bool] | None:
    """Enumerate an exact declared family of (fraction, local, background)."""
    if (
        type(observation) is not Q
        or not 0 <= observation <= 1
        or type(threshold) is not Q
        or not 0 <= threshold <= 1
    ):
        raise ValueError("unit-interval observation and threshold required")
    if (
        not isinstance(candidates, tuple)
        or not candidates
        or any(
            not isinstance(row, tuple)
            or len(row) != 3
            or any(type(x) is not Q or not 0 <= x <= 1 for x in row)
            for row in candidates
        )
    ):
        raise ValueError(
            "nonempty exact candidate triples in the unit interval required"
        )
    feasible = tuple(
        a
        for a, local, background in candidates
        if a * local + (1 - a) * background == observation
    )
    if not feasible:
        return None
    low, high = min(feasible), max(feasible)
    return low, high, low >= threshold


def regional_cover_bounds(
    observation: Q, candidates: tuple[tuple[Q, Q, Q], ...]
) -> tuple[Q, Q] | None:
    """Bound the background cereal share over the same finite feasible fiber."""
    if local_fraction_bounds(observation, candidates, Q(0)) is None:
        return None
    feasible = tuple(
        background
        for a, local, background in candidates
        if a * local + (1 - a) * background == observation
    )
    return min(feasible), max(feasible)
