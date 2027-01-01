"""A common Lyapunov certificate for a synthetic equilibrium family."""

from dataclasses import dataclass
from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


@dataclass(frozen=True, slots=True)
class UniformDecay:
    """The family x' = -rate*(x-equilibrium), with fixed parameters."""

    equilibrium: Interval
    rate: Interval
    radius: Fraction

    def __post_init__(self) -> None:
        if (
            self.rate.lower <= 0
            or type(self.radius) is not Fraction
            or self.radius <= 0
        ):
            raise ValueError("positive rate lower bound and local radius are required")

    def derivative_upper(self, displacement: Fraction) -> Fraction:
        """Upper bound on V' for V=(x-equilibrium)^2 over the shared domain."""
        if type(displacement) is not Fraction or abs(displacement) > self.radius:
            raise ValueError("displacement is outside the shared local domain")
        return -2 * self.rate.lower * displacement**2


def quadratic_candidate(coefficient: Fraction, lower_rate: Fraction) -> bool:
    """Certify this one candidate only; failure is not an instability claim."""
    if type(coefficient) is not Fraction or type(lower_rate) is not Fraction:
        raise ValueError("exact rational coefficient and rate bound required")
    return coefficient > 0 and lower_rate > 0
