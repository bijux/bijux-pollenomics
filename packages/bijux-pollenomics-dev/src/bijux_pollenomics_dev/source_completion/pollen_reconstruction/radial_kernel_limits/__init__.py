"""Exact synthetic controls for a singular radial power law.

For the pure two-dimensional area kernel k(r) = r**(-alpha), polar
integration on a disk of radius R gives 2*pi*integral(r**(1-alpha) dr).
For alpha != 2, the mass between positive radii a and R is
2*pi*(R**(2-alpha)-a**(2-alpha))/(2-alpha). Its limit as a tends to zero
is finite exactly when alpha < 2. At alpha = 2, the mass is 2*pi*log(R/a);
for alpha > 2 the inner-radius limit diverges as a power. For a different
kernel, an upper power-law bound can establish convergence but cannot alone
establish divergence; the latter requires an appropriate lower bound or
asymptotic equivalence.

For 0 <= alpha < 2, 0 < epsilon <= R, and a measurable source bounded in
absolute value by M on the disk, use k_epsilon(r)=max(r,epsilon)**(-alpha).
The kernel difference is nonnegative and supported within epsilon, so the
absolute error is at most

    pi * M * alpha/(2-alpha) * epsilon**(2-alpha).

The bound follows by integrating the exact difference. It is attained by a
constant source of magnitude M; it is not a bound for an arbitrary unbounded
source or a different regularization. The returned representation is symbolic
because rational inputs need not produce a rational fractional power.

This is not a physical GPM or LSM certificate. The maintained circular-receiver
GPM path integrates a radial survival law over a disk and annulus; its
adaptive error estimate is explicitly nonrigorous. The experimental `1overd`
path fits LOESS to discrete positive distances, not to this pure area density.
No historical receiver geometry, source bound or physical kernel equivalence
is established by these controls.
"""

from __future__ import annotations

from fractions import Fraction


def unit_disk_integral_over_pi(alpha: Fraction) -> Fraction:
    """Return the pure kernel's unit-disk integral divided by pi when finite."""
    if not isinstance(alpha, Fraction):
        raise ValueError("The exponent must be an exact fraction")
    if alpha >= 2:
        raise ValueError("The pure radial kernel is not locally integrable")
    return Fraction(2) / (2 - alpha)


def cap_error_expression(
    *, alpha: Fraction, epsilon: Fraction, radius: Fraction, source_bound: Fraction
) -> tuple[Fraction, Fraction, Fraction]:
    """Return (coefficient of pi, epsilon, exponent) for the error bound."""
    if any(
        not isinstance(value, Fraction)
        for value in (alpha, epsilon, radius, source_bound)
    ):
        raise ValueError("The inputs must be exact fractions")
    if not (0 <= alpha < 2 and 0 < epsilon <= radius and source_bound >= 0):
        raise ValueError("The exponent, radii or source bound is outside its domain")
    return source_bound * alpha / (2 - alpha), epsilon, 2 - alpha


def inverse_square_annulus_log_ratio(inner: Fraction, outer: Fraction) -> Fraction:
    """Return R/a in the exact divergent expression 2*pi*log(R/a)."""
    if not isinstance(inner, Fraction) or not isinstance(outer, Fraction):
        raise ValueError("The radii must be exact fractions")
    if not 0 < inner < outer:
        raise ValueError("The annulus requires 0 < inner < outer")
    return outer / inner


def inverse_cube_annulus_over_pi(inner: Fraction, outer: Fraction) -> Fraction:
    """Return the exact r**(-3) annular integral divided by pi."""
    if not isinstance(inner, Fraction) or not isinstance(outer, Fraction):
        raise ValueError("The radii must be exact fractions")
    if not 0 < inner < outer:
        raise ValueError("The annulus requires 0 < inner < outer")
    return 2 * (1 / inner - 1 / outer)
