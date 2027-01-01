"""Exact minimum-variance linear contrasts under nuisance constraints."""

from __future__ import annotations

from fractions import Fraction

from .experiments import Matrix


def _solve(matrix: Matrix, vector: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    n = len(matrix)
    if n == 0 or len(vector) != n or any(len(row) != n for row in matrix):
        raise ValueError("A nonempty square linear system is required")
    rows = [list(row) + [value] for row, value in zip(matrix, vector, strict=True)]
    for j in range(n):
        pivot = next((i for i in range(j, n) if rows[i][j]), None)
        if pivot is None:
            raise ValueError("Singular linear system")
        rows[j], rows[pivot] = rows[pivot], rows[j]
        scale = rows[j][j]
        rows[j] = [v / scale for v in rows[j]]
        for i in range(n):
            if i != j:
                factor = rows[i][j]
                rows[i] = [
                    a - factor * b for a, b in zip(rows[i], rows[j], strict=True)
                ]
    return tuple(row[-1] for row in rows)


def minimum_variance_weights(
    covariance: Matrix, constraints: Matrix, targets: tuple[Fraction, ...]
) -> tuple[tuple[Fraction, ...], Fraction]:
    """Minimize wᵀΣw subject to rows Cw=b, dropping only redundant rows."""
    n = len(covariance)
    if (
        n == 0
        or any(len(row) != n for row in covariance)
        or any(covariance[i][j] != covariance[j][i] for i in range(n) for j in range(n))
    ):
        raise ValueError("Covariance must be nonempty, square and symmetric")
    if any(not isinstance(v, Fraction) for row in covariance for v in row):
        raise ValueError("Covariance entries must be exact fractions")
    if (
        len(targets) != len(constraints)
        or any(len(row) != n for row in constraints)
        or any(not isinstance(v, Fraction) for row in constraints for v in row)
        or any(not isinstance(v, Fraction) for v in targets)
    ):
        raise ValueError("Constraint and target axes must contain exact fractions")
    # Exact LDLᵀ pivots establish positive definiteness, not merely invertibility.
    lower = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    diagonal: list[Fraction] = []
    for i in range(n):
        pivot = covariance[i][i] - sum(
            (lower[i][k] ** 2 * diagonal[k] for k in range(i)), Fraction()
        )
        if pivot <= 0:
            raise ValueError("Covariance must be positive definite")
        diagonal.append(pivot)
        for j in range(i + 1, n):
            lower[j][i] = (
                covariance[j][i]
                - sum(
                    (lower[j][k] * lower[i][k] * diagonal[k] for k in range(i)),
                    Fraction(),
                )
            ) / pivot
    # Row reduction on [C|b] detects inconsistency and retains a full-rank basis.
    rows = [
        list(row) + [target] for row, target in zip(constraints, targets, strict=True)
    ]
    rank = 0
    for j in range(n):
        pivot_index = next((i for i in range(rank, len(rows)) if rows[i][j]), None)
        if pivot_index is None:
            continue
        rows[rank], rows[pivot_index] = rows[pivot_index], rows[rank]
        scale = rows[rank][j]
        rows[rank] = [v / scale for v in rows[rank]]
        for i in range(len(rows)):
            if i != rank:
                factor = rows[i][j]
                rows[i] = [
                    a - factor * b for a, b in zip(rows[i], rows[rank], strict=True)
                ]
        rank += 1
        if rank == len(rows):
            break
    if any(not any(row[:-1]) and row[-1] for row in rows):
        raise ValueError("Linear contrast constraints are infeasible")
    if not rank:
        return (Fraction(),) * n, Fraction()
    basis = tuple(tuple(row[:-1]) for row in rows[:rank])
    rhs = tuple(row[-1] for row in rows[:rank])
    inverse_columns = tuple(_solve(covariance, row) for row in basis)
    gram = tuple(
        tuple(
            sum((basis[i][k] * inverse_columns[j][k] for k in range(n)), Fraction())
            for j in range(rank)
        )
        for i in range(rank)
    )
    multipliers = _solve(gram, rhs)
    weights = tuple(
        sum((inverse_columns[j][k] * multipliers[j] for j in range(rank)), Fraction())
        for k in range(n)
    )
    variance = sum(
        (
            weights[i] * covariance[i][j] * weights[j]
            for i in range(n)
            for j in range(n)
        ),
        Fraction(),
    )
    return weights, variance
