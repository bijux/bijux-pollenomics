"""Exact mass accounting for declared ecological hierarchy mappings."""

from fractions import Fraction


def column_residuals(
    matrix: tuple[tuple[Fraction, ...], ...],
) -> tuple[Fraction, ...]:
    """Return mapped mass minus input mass for each fine-category basis.

    Rows are declared coarse categories and columns are fine categories. A
    separately represented unresolved category is a row, never an automatic
    renormalization of the declared mapping.
    """
    if (
        not isinstance(matrix, tuple)
        or not matrix
        or any(not isinstance(row, tuple) or not row for row in matrix)
        or any(len(row) != len(matrix[0]) for row in matrix)
        or any(type(x) is not Fraction or x < 0 for row in matrix for x in row)
    ):
        raise ValueError(
            "a nonempty rectangular nonnegative rational matrix is required"
        )
    return tuple(
        sum((row[i] for row in matrix), Fraction()) - 1 for i in range(len(matrix[0]))
    )


def map_cover(
    matrix: tuple[tuple[Fraction, ...], ...], fine: tuple[Fraction, ...]
) -> tuple[Fraction, ...]:
    """Apply a declared allocation without silently closing missing mass."""
    residuals = column_residuals(matrix)
    if (
        not isinstance(fine, tuple)
        or len(fine) != len(residuals)
        or any(type(v) is not Fraction or v < 0 for v in fine)
        or sum(fine, Fraction()) != 1
    ):
        raise ValueError("a nonnegative closed fine-category composition is required")
    return tuple(
        sum(
            (coefficient * value for coefficient, value in zip(row, fine, strict=True)),
            Fraction(),
        )
        for row in matrix
    )
