"""Exact lower certificates for a synthetic two-cover error ellipsoid."""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt


@dataclass(frozen=True)
class Certificate:
    """A verified feasible contrast and a valid lower bound on its optimum."""

    candidate: Fraction
    lower: Fraction

    @property
    def sharp(self) -> bool:
        """Equal primal and dual values certify attainment and global optimality."""
        return self.candidate == self.lower


def _parameters(
    center: tuple[Fraction, Fraction], rho: Fraction, radius: Fraction
) -> None:
    if (
        not isinstance(center, tuple)
        or len(center) != 2
        or any(type(x) is not Fraction for x in center)
        or type(rho) is not Fraction
        or not -1 < rho < 1
        or type(radius) is not Fraction
        or radius < 0
    ):
        raise ValueError(
            "exact center, positive-definite correlation and nonnegative radius required"
        )


def _exact_sqrt(value: Fraction) -> Fraction:
    numerator, denominator = isqrt(value.numerator), isqrt(value.denominator)
    if (
        numerator * numerator != value.numerator
        or denominator * denominator != value.denominator
    ):
        raise ValueError("contrast variance needs an exact rational square root")
    return Fraction(numerator, denominator)


def lower_certificate(
    center: tuple[Fraction, Fraction],
    rho: Fraction,
    radius: Fraction,
    candidate: tuple[Fraction, Fraction],
) -> Certificate:
    """Bound v1−v2 for A=I, Σ=[[1,ρ],[ρ,1]] and v∈[0,1]².

    A feasible witness is required. The dual bound relaxes the cover box and
    is not asserted sharp unless it equals the candidate's exact objective.
    """
    _parameters(center, rho, radius)
    if (
        not isinstance(candidate, tuple)
        or len(candidate) != 2
        or any(type(x) is not Fraction or not 0 <= x <= 1 for x in candidate)
    ):
        raise ValueError("a unit-box exact candidate is required")
    d1, d2 = candidate[0] - center[0], candidate[1] - center[1]
    if (d1 * d1 - 2 * rho * d1 * d2 + d2 * d2) > radius**2 * (1 - rho**2):
        raise ValueError("candidate is outside the declared ellipsoid")
    contrast = candidate[0] - candidate[1]
    lower = center[0] - center[1]
    if radius != 0:
        lower -= radius * _exact_sqrt(2 - 2 * rho)
    return Certificate(contrast, lower)


def axis_excludes_box(
    center: tuple[Fraction, Fraction], rho: Fraction, radius: Fraction
) -> bool:
    """Prove infeasibility when an error-coordinate bound misses the unit box.

    False is unresolved, not proof of feasibility. The covariance diagonal is
    one, so every feasible residual coordinate has absolute value at most r.
    """
    _parameters(center, rho, radius)
    return any(value < -radius or value > 1 + radius for value in center)


def direction_from_joint_support(
    center: tuple[Fraction, Fraction],
    rho: Fraction,
    radius: Fraction,
    candidate: tuple[Fraction, Fraction],
) -> str:
    """Certify a strict paired direction, or retain an unresolved result.

    Both bounds use the same joint ellipsoid. They are support bounds, not
    confidence intervals, and the candidate establishes nonempty support.
    """
    lower = lower_certificate(center, rho, radius, candidate).lower
    reverse = lower_certificate(center[::-1], rho, radius, candidate[::-1]).lower
    if lower > 0:
        return "positive"
    if reverse > 0:
        return "negative"
    return "unresolved"
