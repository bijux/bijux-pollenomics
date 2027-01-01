"""Absorbing-grid particle observations and exact continuum comparison."""

from fractions import Fraction


def boundary_probability(
    interior: int, intervals: int, diffusivity: Fraction
) -> Fraction:
    """Return probability of the left boundary for the stated symmetric model."""
    if (
        type(intervals) is not int
        or intervals < 2
        or type(interior) is not int
        or not 0 < interior < intervals
        or type(diffusivity) is not Fraction
        or diffusivity <= 0
    ):
        raise ValueError("positive diffusivity and a valid interior grid node required")
    return Fraction(intervals - interior, intervals)


def particle_bounds(
    interior: int, intervals: int, walks: tuple[tuple[int, ...], ...], epsilon: Fraction
) -> tuple[Fraction, Fraction, Fraction]:
    """Bound left-hit frequency and IID Monte Carlo failure given supplied paths.

    +1 and −1 are declared fair independent grid steps. A path cut off before
    hitting either boundary is censored, never silently classified as loss.
    This routine checks paths but cannot authenticate the sampling law.
    """
    boundary_probability(interior, intervals, Fraction(1))
    if (
        not isinstance(walks, tuple)
        or not walks
        or type(epsilon) is not Fraction
        or not 0 < epsilon <= 1
    ):
        raise ValueError("nonempty paths and positive unit error tolerance required")
    hits = censored = 0
    for walk in walks:
        if not isinstance(walk, tuple) or any(
            type(step) is not int or step not in (-1, 1) for step in walk
        ):
            raise ValueError("paths require exact unit grid steps")
        position = interior
        for step in walk:
            if position in (0, intervals):
                raise ValueError("a stopped path cannot continue after absorption")
            position += step
        hits += position == 0
        censored += 0 < position < intervals
    n = len(walks)
    lower = max(Fraction(0), Fraction(hits, n) - epsilon)
    upper = min(Fraction(1), Fraction(hits + censored, n) + epsilon)
    failure = min(Fraction(1), Fraction(2) / (1 + 2 * n * epsilon**2))
    return lower, upper, failure
