"""Exact derivative and frequency controls for a synthetic time warp."""

from fractions import Fraction


def warped_time(depth: Fraction) -> Fraction:
    """Map depth d∈[0,1] to historical time (d+d²)/2."""
    if not isinstance(depth, Fraction) or not 0 <= depth <= 1:
        raise ValueError("depth must be an exact fraction in [0,1]")
    return (depth + depth**2) / 2


def instantaneous_frequency(depth: Fraction) -> Fraction:
    """Historical cycles per time unit for one depth cycle under the warp."""
    warped_time(depth)
    return 2 / (1 + 2 * depth)


def affine_depth_frequency(historical_frequency: Fraction, scale: Fraction) -> Fraction:
    """Map historical cycles/time to cycles/depth for t=scale*d."""
    if (
        not isinstance(historical_frequency, Fraction)
        or not isinstance(scale, Fraction)
        or historical_frequency < 0
        or scale <= 0
    ):
        raise ValueError("nonnegative frequency and positive exact scale required")
    return historical_frequency * scale
