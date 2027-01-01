"""Exact autocovariances and step-filter sensitivity controls."""

from fractions import Fraction


def autocovariance(
    lag: int,
    phi: Fraction,
    variance: Fraction,
    weights: tuple[Fraction, ...],
    noise: Fraction = Fraction(0),
) -> Fraction:
    """Autocovariance of a stationary AR(1) after a finite linear filter."""
    if (
        type(lag) is not int
        or lag < 0
        or not isinstance(phi, Fraction)
        or not -1 < phi < 1
        or not isinstance(variance, Fraction)
        or variance <= 0
        or not isinstance(noise, Fraction)
        or noise < 0
        or not weights
        or any(not isinstance(w, Fraction) for w in weights)
    ):
        raise ValueError("valid exact stationary process, filter and noise required")
    return sum(
        (
            a * b * variance * phi ** abs(lag + i - j)
            for i, a in enumerate(weights)
            for j, b in enumerate(weights)
        ),
        Fraction(0),
    ) + (noise if lag == 0 else 0)


def step_response(time: Fraction, onset: Fraction, width: Fraction) -> Fraction:
    """Return the box-filtered unit step at one time for strictly positive width."""
    if any(not isinstance(x, Fraction) for x in (time, onset, width)) or width <= 0:
        raise ValueError("exact times and positive mixing width required")
    return max(Fraction(0), min(Fraction(1), (time - onset) / width))


def interior_jacobian_determinant(
    t1: Fraction, t2: Fraction, onset: Fraction, width: Fraction
) -> Fraction:
    """Return det ∂(g(t1),g(t2))/∂(onset,width) inside both ramps."""
    if (
        any(not isinstance(x, Fraction) for x in (t1, t2, onset, width))
        or width <= 0
        or not onset < t1 < t2 < onset + width
    ):
        raise ValueError(
            "ordered samples strictly inside one positive-width ramp required"
        )
    return (t2 - t1) / width**3
