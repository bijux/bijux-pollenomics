"""Mass-preserving refinement checks for conditional radial bounds."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class RingBound:
    """Exact mass and first-anchor interval for an already enclosed ring."""

    mass: Fraction
    lower: Fraction
    upper: Fraction

    def __post_init__(self) -> None:
        if not all(
            isinstance(v, Fraction) for v in (self.mass, self.lower, self.upper)
        ):
            raise ValueError("Ring inputs must be exact fractions")
        if self.mass < 0 or not 0 <= self.lower <= self.upper <= 1:
            raise ValueError("Ring mass and bounds are invalid")


def refine_ring(
    parent: RingBound, children: tuple[RingBound, ...]
) -> tuple[Fraction, Fraction]:
    """Return child weighted bounds only if their exact masses preserve the parent.

    The caller must separately establish that each child interval bounds the
    corresponding field. Numerical quadrature estimates are not exact masses.
    """
    if (
        not children
        or sum((child.mass for child in children), Fraction(0)) != parent.mass
    ):
        raise ValueError("Child ring masses do not equal the parent mass")
    if any(
        child.lower < parent.lower or child.upper > parent.upper for child in children
    ):
        raise ValueError(
            "Child ring enclosure is not contained in the parent enclosure"
        )
    lower = sum((child.mass * child.lower for child in children), Fraction(0))
    upper = sum((child.mass * child.upper for child in children), Fraction(0))
    return lower, upper
