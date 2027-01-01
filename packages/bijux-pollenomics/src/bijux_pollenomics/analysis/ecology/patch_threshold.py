"""Exact two-patch linear stability classification for nonnegative matrices."""

from fractions import Fraction
from typing import Literal

Position = Literal["below", "critical", "above"]


def threshold(
    matrix: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
) -> Position:
    """Compare the Perron root of a nonnegative two-by-two matrix with one."""
    if len(matrix) != 2 or any(len(row) != 2 for row in matrix):
        raise ValueError("a two-by-two matrix is required")
    if any(type(value) is not Fraction or value < 0 for row in matrix for value in row):
        raise ValueError("matrix entries must be nonnegative rationals")
    (a, b), (c, d) = matrix
    remainder = 2 - a - d
    discriminant = (a - d) ** 2 + 4 * b * c
    if remainder > 0 and remainder**2 > discriminant:
        return "below"
    if remainder >= 0 and remainder**2 == discriminant:
        return "critical"
    return "above"


def continuous_threshold(
    dispersal: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    gain: Fraction,
    extinction: Fraction,
) -> Position:
    """Compare spectral abscissa of gain*dispersal - extinction*I with zero."""
    if (
        type(gain) is not Fraction
        or type(extinction) is not Fraction
        or gain < 0
        or extinction <= 0
    ):
        raise ValueError("gain must be nonnegative and extinction positive")
    threshold(dispersal)  # Validate the graph even when the gain is zero.
    (a, b), (c, d) = dispersal
    return threshold(
        (
            (gain * a / extinction, gain * b / extinction),
            (gain * c / extinction, gain * d / extinction),
        )
    )


def nonlinear_update(state: Fraction) -> Fraction:
    """Bounded synthetic update that is locally expanding but can reach zero."""
    if type(state) is not Fraction or not 0 <= state <= 1:
        raise ValueError("state must be a rational in [0,1]")
    if state <= Fraction(1, 4):
        return 2 * state
    if state < Fraction(1, 2):
        return 1 - 2 * state
    return Fraction(0)
