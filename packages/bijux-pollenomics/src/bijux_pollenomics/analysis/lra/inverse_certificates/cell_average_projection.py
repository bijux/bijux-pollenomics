"""Exact projected-source integral and conditional H1 error bound."""

from fractions import Fraction


def linear_source_integral(cells: int) -> tuple[Fraction, Fraction]:
    """Integrate x times the cell-average projection of v(x)=x on [0,1].

    Returns the exact projected integral and its exact error from ∫x²dx.
    """
    if type(cells) is not int or not 1 <= cells <= 10000:
        raise ValueError("a finite positive cell count is required")
    n = cells
    projected = sum(
        (Fraction(2 * i + 1, 2 * n) * Fraction(2 * i + 1, 2 * n * n) for i in range(n)),
        Fraction(),
    )
    error = Fraction(1, 3) - projected
    return projected, error


def h1_forward_bound(
    cells: int, operator_norm_bound: Fraction, gradient_norm_bound: Fraction
) -> Fraction:
    """Return C_K h ||v'|| for uniform h=1/n and supplied nonnegative bounds."""
    if (
        type(cells) is not int
        or not 1 <= cells <= 10000
        or any(
            type(x) is not Fraction or x < 0
            for x in (operator_norm_bound, gradient_norm_bound)
        )
    ):
        raise ValueError(
            "valid cell count and exact nonnegative qualified bounds required"
        )
    return operator_norm_bound * gradient_norm_bound / cells
