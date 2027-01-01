"""Exact controls for a synthetic two-cell inverse with graph variation."""

from fractions import Fraction


def objective(
    cover: tuple[Fraction, Fraction],
    observation: Fraction,
    penalty: Fraction,
    *,
    connected: bool,
) -> Fraction:
    """Evaluate squared sum residual plus the single-edge variation penalty."""
    if len(cover) != 2 or any(
        not isinstance(x, Fraction) or not 0 <= x <= 1 for x in cover
    ):
        raise ValueError("two exact unit-interval cell covers are required")
    if (
        not isinstance(observation, Fraction)
        or not isinstance(penalty, Fraction)
        or penalty <= 0
    ):
        raise ValueError("exact observation and positive penalty are required")
    residual = sum(cover) - observation
    return residual**2 + (penalty * abs(cover[0] - cover[1]) if connected else 0)


def anchored_optimum(observation: Fraction, penalty: Fraction) -> Fraction:
    """Minimize (x-observation)^2 + penalty*x for x in [0, 1]."""
    if (
        not isinstance(observation, Fraction)
        or not isinstance(penalty, Fraction)
        or penalty <= 0
    ):
        raise ValueError("exact observation and positive penalty are required")
    return min(Fraction(1), max(Fraction(0), observation - penalty / 2))
