"""Exact coefficients for a synthetic periodic transport calculation."""

from fractions import Fraction


def normalized_response_offset_coefficient(periods: int) -> Fraction:
    """Return c such that response minus 1/2 equals c/π.

    Vegetation is 1/2 + sin(2π n x)/4 and the normalized receiver is
    (1+x)/(3/2), on [0,1] with exactly n periods.
    """
    if type(periods) is not int or periods < 1:
        raise ValueError("a positive integer number of periods is required")
    return Fraction(-1, 12 * periods)


def varying_kernel_gap() -> Fraction:
    """Return the offset with receiver 1+sin(2π n x), for any positive n."""
    return Fraction(1, 8)
