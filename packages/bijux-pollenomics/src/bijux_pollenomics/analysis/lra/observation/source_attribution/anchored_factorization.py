"""Recover a finite nonnegative factorization from qualified pure anchors."""

from fractions import Fraction

Matrix = tuple[tuple[Fraction, ...], ...]


def _solve(columns: Matrix, target: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    """Solve a full-column-rank rational system, checking every row."""
    m, r = len(columns), len(columns[0])
    matrix = [list(row) + [value] for row, value in zip(columns, target, strict=True)]
    for col in range(r):
        pivot_row = col
        pivot = next((i for i in range(pivot_row, m) if matrix[i][col]), None)
        if pivot is None:
            raise ValueError("Anchor columns are rank deficient")
        matrix[pivot_row], matrix[pivot] = matrix[pivot], matrix[pivot_row]
        scale = matrix[pivot_row][col]
        matrix[pivot_row] = [x / scale for x in matrix[pivot_row]]
        for row in range(m):
            if row != pivot_row:
                scale = matrix[row][col]
                matrix[row] = [
                    a - scale * b
                    for a, b in zip(matrix[row], matrix[pivot_row], strict=True)
                ]
    if any(not any(row[:r]) and row[r] != 0 for row in matrix):
        raise ValueError("An observation is outside the anchor span")
    solution = tuple(matrix[col][r] for col in range(r))
    if any(value < 0 for value in solution):
        raise ValueError("An observation is outside the nonnegative anchor cone")
    return solution


def recover_anchored(data: Matrix, anchors: tuple[int, ...]) -> tuple[Matrix, Matrix]:
    """Return normalized source columns W and contributions H for Y=WH.

    ``data`` has receiver rows and observation columns; anchor j is a known
    observation with contribution from exactly one source and positive scale.
    Physical purity of those observations is an external assumption.
    """
    if not data or not data[0] or any(len(row) != len(data[0]) for row in data):
        raise ValueError("A nonempty rectangular data matrix is required")
    if any(type(x) is not Fraction or x < 0 for row in data for x in row):
        raise ValueError("Data must be exact and nonnegative")
    if (
        not anchors
        or any(type(j) is not int or not 0 <= j < len(data[0]) for j in anchors)
        or len(set(anchors)) != len(anchors)
    ):
        raise ValueError("Distinct in-range anchor columns are required")
    totals = tuple(sum((row[j] for row in data), Fraction()) for j in anchors)
    if any(total == 0 for total in totals):
        raise ValueError("Every anchor must have positive scale")
    sources = tuple(
        tuple(row[j] / total for j, total in zip(anchors, totals, strict=True))
        for row in data
    )
    columns = tuple(
        _solve(sources, tuple(row[j] for row in data)) for j in range(len(data[0]))
    )
    contributions = tuple(
        tuple(column[i] for column in columns) for i in range(len(anchors))
    )
    return sources, contributions
