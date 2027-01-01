"""Synthetic homogeneous Fisher–KPP wave and speed controls."""

from fractions import Fraction
from math import exp, isfinite, sqrt


def speed_squared_bounds(
    parameters: tuple[tuple[Fraction, Fraction], ...], reaction: str = "logistic"
) -> tuple[Fraction, Fraction]:
    """Enclose squared minimal speeds over a nonempty finite joint family."""
    if reaction != "logistic":
        raise ValueError("the certificate only applies to the logistic KPP reaction")
    if not parameters or any(
        not isinstance(d, Fraction) or not isinstance(r, Fraction) or d <= 0 or r <= 0
        for d, r in parameters
    ):
        raise ValueError("positive exact diffusion and growth pairs are required")
    squared = tuple(4 * d * r for d, r in parameters)
    return min(squared), max(squared)


def explicit_wave(z: float, diffusion: float, growth: float, capacity: float) -> float:
    """Evaluate a smooth logistic traveling wave with c=5√(Dr/6)."""
    if (
        not all(isfinite(v) for v in (z, diffusion, growth, capacity))
        or min(diffusion, growth, capacity) <= 0
    ):
        raise ValueError("finite coordinate and positive finite parameters required")
    scale = sqrt(growth) / sqrt(diffusion) / sqrt(6)
    if not isfinite(scale) or scale == 0:
        raise ValueError("parameter scale exceeds floating-point range")
    t = z * scale
    if t >= 0:
        e = exp(-t)
        fraction = e / (1 + e)
    else:
        fraction = 1 / (1 + exp(t))
    return capacity * fraction**2
