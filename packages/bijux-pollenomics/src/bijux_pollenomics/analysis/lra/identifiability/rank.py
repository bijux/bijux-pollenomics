"""Exact row-space identification in a finite linear inverse."""

from fractions import Fraction


def rank(rows: tuple[tuple[Fraction, ...], ...], columns: int) -> int:
    """Compute rational matrix rank, including the empty observation matrix."""
    if (
        type(columns) is not int
        or columns < 1
        or any(
            len(row) != columns or any(type(x) is not Fraction for x in row)
            for row in rows
        )
    ):
        raise ValueError("a rectangular exact matrix with positive width is required")
    matrix = [list(row) for row in rows]
    pivot_row = 0
    for col in range(columns):
        pivot = next((i for i in range(pivot_row, len(matrix)) if matrix[i][col]), None)
        if pivot is None:
            continue
        matrix[pivot_row], matrix[pivot] = matrix[pivot], matrix[pivot_row]
        scale = matrix[pivot_row][col]
        matrix[pivot_row] = [x / scale for x in matrix[pivot_row]]
        for row in range(pivot_row + 1, len(matrix)):
            factor = matrix[row][col]
            matrix[row] = [
                x - factor * y
                for x, y in zip(matrix[row], matrix[pivot_row], strict=True)
            ]
        pivot_row += 1
        if pivot_row == len(matrix):
            break
    return pivot_row


def identified(
    rows: tuple[tuple[Fraction, ...], ...], target: tuple[Fraction, ...]
) -> bool:
    """Test whether a linear target is constant on every unrestricted fiber."""
    n = len(target)
    if not n or any(type(x) is not Fraction for x in target):
        raise ValueError("a nonempty exact target is required")
    return rank(rows, n) == rank((*rows, target), n)
