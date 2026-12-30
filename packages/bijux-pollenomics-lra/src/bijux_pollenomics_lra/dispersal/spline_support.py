"""Exact shape checks on the declared domain of a represented Hermite spline."""

from dataclasses import dataclass
from fractions import Fraction

from .kernels import lsm_model
from .loess import Loess1D


@dataclass(frozen=True, slots=True)
class SplineRise:
    """A represented cubic derivative strictly positive at an interior radius."""

    segment: int
    radius_m: Fraction
    derivative: Fraction


def increasing_segments(
    model: Loess1D, *, from_m: Fraction, to_m: Fraction
) -> tuple[SplineRise, ...]:
    """Check the complete clipped segments rather than just their knot values.

    In unit segment coordinates the derivative is quadratic. Its maximum
    is at a clipped endpoint or, for a concave derivative, its vertex.
    A positive endpoint also gives a positive interior derivative by
    continuity. In that case bisection yields a strictly interior witness.
    Represented inputs are interpreted as exact rationals.
    """
    domain_lo, domain_hi = map(Fraction, model.domain)
    if not domain_lo <= from_m < to_m <= domain_hi:
        raise ValueError("Requested support is outside the declared spline domain")
    knots = tuple(Fraction(float(v)) for v in model.vertices)
    values = tuple(Fraction(float(v)) for v in model.values)
    slopes = tuple(Fraction(float(v)) for v in model.derivatives)
    witnesses = []
    for i, (left, right) in enumerate(zip(knots[:-1], knots[1:], strict=True)):
        a, b = max(left, from_m), min(right, to_m)
        if a >= b:
            continue
        width = right - left
        lo, hi = (a - left) / width, (b - left) / width
        delta = values[i + 1] - values[i]
        m, n = width * slopes[i], width * slopes[i + 1]
        quadratic, linear = 3 * (m + n - 2 * delta), 2 * (3 * delta - 2 * m - n)

        def derivative(
            t: Fraction,
            a: Fraction = quadratic,
            b: Fraction = linear,
            c: Fraction = m,
            scale: Fraction = width,
        ) -> Fraction:
            return (a * t**2 + b * t + c) / scale

        samples = [lo, hi]
        if quadratic < 0:
            vertex = -linear / (2 * quadratic)
            if lo < vertex < hi:
                samples.append(vertex)
        best = max(samples, key=derivative)
        positive = derivative(best)
        if positive <= 0:
            continue
        # Quarter the step if needed using a Lipschitz bound for the
        # derivative quadratic on t in [0,1]. This avoids iterative search.
        if best in (lo, hi):
            bound = (2 * abs(quadratic) + abs(linear)) / width
            offset = (
                min((hi - lo) / 2, positive / (2 * bound)) if bound else (hi - lo) / 2
            )
            best += offset if best == lo else -offset
        witnesses.append(SplineRise(i, left + best * width, derivative(best)))
    return tuple(witnesses)


def ordinary_lsm_tail_rises() -> dict[int, tuple[SplineRise, ...]]:
    """Review the 15 archived ordinary LSM curves over 95–100 km."""
    first, last = Fraction(95_000), Fraction(100_000)
    return {
        index: increasing_segments(lsm_model(index / 100), from_m=first, to_m=last)
        for index in range(1, 16)
    }
