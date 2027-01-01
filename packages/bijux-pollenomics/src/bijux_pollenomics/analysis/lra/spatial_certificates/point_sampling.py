"""Conditional point-sampling limits on a finite metric grid."""

from __future__ import annotations

from fractions import Fraction


def point_witnesses(
    grid: tuple[Fraction, ...], samples: tuple[Fraction, ...], lipschitz: Fraction
) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction]:
    """Return two [0,1] fields agreeing at samples and a minimax bound.

    Distances are absolute differences on the declared one-dimensional grid.
    The reported bound applies to the worst grid point, not an area mean.
    """
    if (
        not grid
        or len(set(grid)) != len(grid)
        or any(not isinstance(x, Fraction) for x in grid)
    ):
        raise ValueError("Grid coordinates must be distinct exact fractions")
    if (
        not samples
        or any(not isinstance(x, Fraction) for x in samples)
        or len(set(samples)) != len(samples)
        or not set(samples) <= set(grid)
    ):
        raise ValueError("Samples must be a nonempty distinct subset of the grid")
    if not isinstance(lipschitz, Fraction) or lipschitz < 0:
        raise ValueError("Lipschitz bound must be a nonnegative exact fraction")
    distances = tuple(min(abs(point - source) for source in samples) for point in grid)
    lower = (Fraction(0),) * len(grid)
    upper = tuple(min(Fraction(1), lipschitz * distance) for distance in distances)
    return lower, upper, max(upper) / 2
