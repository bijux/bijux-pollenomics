"""Exact shape-family deposition bounds under synthetic analytic fields."""

from fractions import Fraction


def interval_extrema(area: Fraction) -> tuple[Fraction, Fraction]:
    """Extrema of integral of x over measurable subsets of [0,1] of given area."""
    if type(area) is not Fraction or not 0 <= area <= 1:
        raise ValueError("area must be an exact fraction between zero and one")
    return area * area / 2, area - area * area / 2


def ellipse_mean(a: Fraction, b: Fraction) -> Fraction:
    """Mean x²+y² on a uniformly weighted ellipse with positive semiaxes."""
    if type(a) is not Fraction or type(b) is not Fraction or a <= 0 or b <= 0:
        raise ValueError("ellipse semiaxes must be positive exact fractions")
    return (a * a + b * b) / 4


def ellipse_family_bounds(
    a_range: tuple[Fraction, Fraction], b_range: tuple[Fraction, Fraction]
) -> tuple[Fraction, Fraction]:
    """Attained exact range over a nonempty closed semiaxis rectangle."""
    if (
        len(a_range) != 2
        or len(b_range) != 2
        or any(type(x) is not Fraction for x in (*a_range, *b_range))
        or not 0 < a_range[0] <= a_range[1]
        or not 0 < b_range[0] <= b_range[1]
    ):
        raise ValueError("positive ordered semiaxis intervals required")
    return ellipse_mean(a_range[0], b_range[0]), ellipse_mean(a_range[1], b_range[1])


def restricted_interval_mean_bounds(
    left_min: Fraction, left_max: Fraction, length: Fraction
) -> tuple[Fraction, Fraction]:
    """Mean x over translated fixed-length intervals within [0,1]."""
    if (
        any(type(x) is not Fraction for x in (left_min, left_max, length))
        or length <= 0
        or left_min < 0
        or left_min > left_max
        or left_max + length > 1
    ):
        raise ValueError("positive-width intervals must lie in the unit domain")
    return left_min + length / 2, left_max + length / 2


def family_ellipse_mean(
    a: Fraction,
    b: Fraction,
    a_range: tuple[Fraction, Fraction],
    b_range: tuple[Fraction, Fraction],
) -> Fraction:
    """Evaluate only a positive ellipse within the declared bounded family."""
    ellipse_family_bounds(a_range, b_range)
    result = ellipse_mean(a, b)
    if not (a_range[0] <= a <= a_range[1] and b_range[0] <= b <= b_range[1]):
        raise ValueError("ellipse is outside the declared family")
    return result
