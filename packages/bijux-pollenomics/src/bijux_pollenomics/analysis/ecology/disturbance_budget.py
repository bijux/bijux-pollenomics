"""Exact extrema for a finite-switching disturbance-budget model."""

from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


def forest_bounds(initial: Fraction, horizon: int, budget: int) -> Interval:
    """Bound all finite schedules for unit half-life recovery and disturbance.

    Durations are measured in units of the half-life. The domain [0,1] is
    invariant; schedule switches are instantaneous and each regime has finite
    duration. Integer horizon and budget make both sharp extrema rational.
    """
    if (
        type(initial) is not Fraction
        or not 0 <= initial <= 1
        or type(horizon) is not int
        or type(budget) is not int
        or horizon < 0
        or not 0 <= budget <= horizon
    ):
        raise ValueError(
            "initial fraction and feasible nonnegative integer durations required"
        )
    recovery = Fraction(1, 2) ** (horizon - budget)
    disturbance = Fraction(1, 2) ** budget
    early = 1 - (1 - initial * disturbance) * recovery
    late = (1 - (1 - initial) * recovery) * disturbance
    return Interval(late, early)


def nonautonomous_final(
    initial: Fraction, segments: tuple[tuple[Fraction, Fraction, bool], ...]
) -> Fraction:
    """Evaluate exact piecewise-constant forcing with disturbance suppressing flow."""
    if (
        type(initial) is not Fraction
        or not segments
        or any(
            type(duration) is not Fraction
            or duration <= 0
            or type(rate) is not Fraction
            or type(disturbed) is not bool
            for duration, rate, disturbed in segments
        )
    ):
        raise ValueError("exact nonempty positive-duration segments are required")
    return initial + sum(
        (duration * rate for duration, rate, disturbed in segments if not disturbed),
        Fraction(0),
    )
