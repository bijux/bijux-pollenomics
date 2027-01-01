"""Fixed-support midpoint controls for a synthetic deposition integral."""

from fractions import Fraction
from typing import Literal


def midpoint_deposition(n: int, profile: Literal["smooth", "step"]) -> Fraction:
    """Integrate x² or 1{x≥1/3} on [0,1] with n equal midpoint cells."""
    if type(n) is not int or not 0 < n <= 100_000:
        raise ValueError("cell count must be an integer in [1, 100000]")
    if profile not in ("smooth", "step"):
        raise ValueError("unknown synthetic profile")
    total = Fraction(0)
    for i in range(n):
        x = Fraction(2 * i + 1, 2 * n)
        total += x * x if profile == "smooth" else Fraction(x >= Fraction(1, 3))
    return total / n


def smooth_error_bound(n: int) -> Fraction:
    """Bound midpoint error using the verified second derivative of x²."""
    if type(n) is not int or not 0 < n <= 100_000:
        raise ValueError("cell count must be an integer in [1, 100000]")
    return Fraction(1, 12 * n * n)
