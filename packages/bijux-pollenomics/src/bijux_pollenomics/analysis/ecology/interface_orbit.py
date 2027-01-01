"""Conditional orbital bounds for a first-harmonic reaction–diffusion model."""

from fractions import Fraction


def orbital_bound(
    radius: Fraction, time: Fraction, wind_bound: Fraction
) -> tuple[Fraction, Fraction]:
    """Bound normalized shape error and phase displacement at a fixed time.

    The state is the first harmonic r*cos(x-theta), 1/2 <= r <= 1. Forcing
    is a spatially constant advection |w(t)| <= wind_bound. The shape bound
    divides the L2 distance to the instantaneous unit orbit by sqrt(pi).
    """
    if (
        any(type(x) is not Fraction for x in (radius, time, wind_bound))
        or not Fraction(1, 2) <= radius <= 1
        or time < 0
        or wind_bound < 0
    ):
        raise ValueError(
            "exact radius in [1/2,1] and nonnegative time and forcing required"
        )
    shape = (1 - radius) / (1 + Fraction(3, 4) * time)
    displacement = wind_bound * time
    return shape, displacement


def fixed_origin_bound(
    radius: Fraction, time: Fraction, wind_bound: Fraction
) -> Fraction:
    """Bound normalized L2 distance from the original unshifted interface."""
    shape, displacement = orbital_bound(radius, time, wind_bound)
    return shape + displacement
