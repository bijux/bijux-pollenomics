"""Conditional no-fold certificate for an affine scalar equilibrium family."""

from dataclasses import dataclass
from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


def require_nonzero_jacobian(bound: Interval | None, *, verified: bool) -> None:
    """Refuse missing, unverified or zero-containing derivative enclosures."""
    if verified is not True or bound is None or bound.lower <= 0 <= bound.upper:
        raise ValueError("a verified nonzero Jacobian enclosure is required")


@dataclass(frozen=True, slots=True)
class AffineEquilibrium:
    """Roots of g(x,u,a)=a*x-u on a compact nonnegative forcing domain."""

    state_domain: Interval
    forcing: Interval
    slope: Interval

    def __post_init__(self) -> None:
        require_nonzero_jacobian(self.slope, verified=True)
        if self.slope.lower <= 0 or self.forcing.lower < 0:
            raise ValueError("positive slopes and nonnegative forcing are required")
        if (
            self.root_enclosure.lower < self.state_domain.lower
            or self.root_enclosure.upper > self.state_domain.upper
        ):
            raise ValueError("the branch is not contained in the state domain")

    @property
    def root_enclosure(self) -> Interval:
        """The exact root range over the declared compact rectangle."""
        return Interval(
            self.forcing.lower / self.slope.upper, self.forcing.upper / self.slope.lower
        )

    def root(self, forcing: Fraction, slope: Fraction) -> Fraction:
        """Return the exact unique root for one supported parameter pair."""
        if (
            any(type(x) is not Fraction for x in (forcing, slope))
            or not self.forcing.lower <= forcing <= self.forcing.upper
            or not self.slope.lower <= slope <= self.slope.upper
        ):
            raise ValueError("parameters are outside the certified family")
        return forcing / slope
