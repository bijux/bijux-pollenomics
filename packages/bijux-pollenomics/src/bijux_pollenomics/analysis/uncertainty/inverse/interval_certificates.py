"""Exact interval controls for numerical excess and singular inverse sensitivity."""

from fractions import Fraction


def enclosure_width(
    lower: Fraction, upper: Fraction, expansion: Fraction
) -> tuple[Fraction, Fraction, Fraction]:
    """Return exact width, outer width and its sharp additive excess for q(x)=x."""
    if (
        any(type(x) is not Fraction for x in (lower, upper, expansion))
        or lower > upper
        or expansion < 0
    ):
        raise ValueError(
            "nonempty rational interval and nonnegative expansion required"
        )
    width = upper - lower
    return width, width + 2 * expansion, 2 * expansion


def regularized_pair(weight: Fraction) -> tuple[Fraction, Fraction]:
    """Unique minimizer of (x+y-1)^2 + weight*(x^2+y^2), weight > 0."""
    if type(weight) is not Fraction or weight <= 0:
        raise ValueError("a strictly positive rational penalty is required")
    value = 1 / (2 + weight)
    return value, value


def singular_displacement(t: Fraction) -> tuple[Fraction, Fraction]:
    """Fiber distance and data distance for x -> x^2 at x=0, x in [0,1]."""
    if type(t) is not Fraction or not 0 <= t <= 1:
        raise ValueError("t must be a rational number in [0,1]")
    return t, t * t
