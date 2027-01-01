"""Exact finite-support moment witnesses and linear separation certificates."""

from fractions import Fraction
from itertools import combinations

Vector = tuple[Fraction, ...]
Matrix = tuple[Vector, ...]


def _determinant(matrix: Matrix) -> Fraction:
    """Fraction-preserving Gaussian elimination on a square matrix."""
    values = [list(row) for row in matrix]
    result = Fraction(1)
    for i in range(len(values)):
        pivot = next((j for j in range(i, len(values)) if values[j][i]), None)
        if pivot is None:
            return Fraction()
        if pivot != i:
            values[i], values[pivot] = values[pivot], values[i]
            result = -result
        x = values[i][i]
        result *= x
        for j in range(i + 1, len(values)):
            scale = values[j][i] / x
            for k in range(i + 1, len(values)):
                values[j][k] -= scale * values[i][k]
    return result


def validate_moments(means: Vector, second: Matrix | None) -> None:
    """Check necessary closed-composition moment conditions, not sufficiency."""
    if not isinstance(means, tuple) or not isinstance(second, tuple):
        raise ValueError("complete retained means and cross moments are required")
    n = len(means)
    if (
        not 1 <= n <= 6
        or any(type(x) is not Fraction or x < 0 for x in means)
        or sum(means, Fraction()) != 1
        or len(second) != n
        or any(
            not isinstance(row, tuple)
            or len(row) != n
            or any(type(x) is not Fraction or x < 0 for x in row)
            for row in second
        )
    ):
        raise ValueError("exact closed means and nonnegative matching moments required")
    if any(second[i][j] != second[j][i] for i in range(n) for j in range(n)):
        raise ValueError("second moments must be symmetric")
    if any(sum(second[i], Fraction()) != means[i] for i in range(n)):
        raise ValueError("second moments must close to component means")
    covariance = tuple(
        tuple(second[i][j] - means[i] * means[j] for j in range(n)) for i in range(n)
    )
    # A symmetric matrix is PSD exactly when all principal minors are >= 0.
    for size in range(1, n + 1):
        for subset in combinations(range(n), size):
            principal = tuple(tuple(covariance[i][j] for j in subset) for i in subset)
            if _determinant(principal) < 0:
                raise ValueError("centered covariance is not positive semidefinite")


def _features(point: Vector) -> Vector:
    return (Fraction(1), *point, *(x * y for x in point for y in point))


def _columns(grid: tuple[Vector, ...], n: int) -> tuple[Vector, ...]:
    if (
        not isinstance(grid, tuple)
        or not grid
        or any(
            not isinstance(point, tuple)
            or len(point) != n
            or any(type(x) is not Fraction or x < 0 for x in point)
            or sum(point, Fraction()) != 1
            for point in grid
        )
    ):
        raise ValueError("nonempty exact simplex grid required")
    return tuple(_features(point) for point in grid)


def _target(means: Vector, second: Matrix) -> Vector:
    return (Fraction(1), *means, *(x for row in second for x in row))


def is_witness(
    grid: tuple[Vector, ...], means: Vector, second: Matrix, weights: Vector
) -> bool:
    """Check exact nonnegative masses realize each mean and cross moment."""
    validate_moments(means, second)
    columns = _columns(grid, len(means))
    if (
        not isinstance(weights, tuple)
        or len(weights) != len(columns)
        or any(type(w) is not Fraction or w < 0 for w in weights)
    ):
        raise ValueError("nonnegative exact grid weights required")
    target = _target(means, second)
    return all(
        sum(
            (w * column[i] for w, column in zip(weights, columns, strict=True)),
            Fraction(),
        )
        == b
        for i, b in enumerate(target)
    )


def is_separating_certificate(
    grid: tuple[Vector, ...], means: Vector, second: Matrix, dual: Vector
) -> bool:
    """Check yᵀA ≥ 0 and yᵀb < 0, ruling out any nonnegative weights."""
    validate_moments(means, second)
    columns = _columns(grid, len(means))
    target = _target(means, second)
    if (
        not isinstance(dual, tuple)
        or len(dual) != len(target)
        or any(type(x) is not Fraction for x in dual)
    ):
        raise ValueError("exact dual coefficients must match all moment axes")
    return (
        all(
            sum((a * b for a, b in zip(dual, column, strict=True)), Fraction()) >= 0
            for column in columns
        )
        and sum((a * b for a, b in zip(dual, target, strict=True)), Fraction()) < 0
    )
