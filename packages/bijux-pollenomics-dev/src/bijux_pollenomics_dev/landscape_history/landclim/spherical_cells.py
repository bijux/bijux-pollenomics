"""Rational enclosures for the LandClim one-degree spherical area model."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from math import ceil, factorial, floor


@dataclass(frozen=True)
class Enclosure:
    """Inclusive exact lower and upper endpoints for a represented quantity."""

    lower: Fraction
    upper: Fraction

    def __post_init__(self) -> None:
        """Reject a reversed interval."""
        if self.lower > self.upper:
            raise ValueError("Reversed spherical-model enclosure")

    def difference(self, other: Enclosure) -> Enclosure:
        """Enclose subtraction with unknown dependence between operands."""
        return Enclosure(self.lower - other.upper, self.upper - other.lower)

    def as_strings(self) -> tuple[str, str]:
        """Serialize both endpoints without floating-point conversion."""
        return str(self.lower), str(self.upper)


def _alternating_pair(terms: list[Fraction]) -> Enclosure:
    total = sum(terms, Fraction())
    previous = total - terms[-1]
    return Enclosure(min(total, previous), max(total, previous))


@cache
def _pi() -> Enclosure:
    """Use Machin's identity with alternating arctangent remainders."""
    fifth, two_hundred_thirty_ninth = (
        _alternating_pair(
            [Fraction((-1) ** k, (2 * k + 1) * q ** (2 * k + 1)) for k in range(n + 1)]
        )
        for q, n in ((5, 34), (239, 10))
    )
    return Enclosure(
        16 * fifth.lower - 4 * two_hundred_thirty_ninth.upper,
        16 * fifth.upper - 4 * two_hundred_thirty_ninth.lower,
    )


def _cosine(angle: Fraction) -> Enclosure:
    return _alternating_pair(
        [(-1) ** k * angle ** (2 * k) / factorial(2 * k) for k in range(16)]
    )


def _sine(angle: Fraction) -> Enclosure:
    return _alternating_pair(
        [(-1) ** k * angle ** (2 * k + 1) / factorial(2 * k + 1) for k in range(8)]
    )


def _outward(lower: Fraction, upper: Fraction) -> Enclosure:
    scale = 10**24
    return Enclosure(
        Fraction(floor(lower * scale), scale), Fraction(ceil(upper * scale), scale)
    )


@cache
def relative_area(latitude: Fraction) -> Enclosure:
    """Enclose the positive cosine weight for a supported Swedish grid centre."""
    if not 55 <= latitude <= 70:
        raise ValueError("Spherical support requires a Swedish grid centre in 55–70°N")
    pi = _pi()
    # Cosine decreases on this domain. The arguments are below 1.23 radians,
    # making consecutive Taylor partial sums valid outward bounds.
    lower = _cosine(latitude * pi.upper / 180).lower
    upper = _cosine(latitude * pi.lower / 180).upper
    return _outward(lower, upper)


@cache
def square_kilometre_factor() -> Enclosure:
    """Enclose the common factor for full rectangular one-degree source cells."""
    pi = _pi()
    lower_sine = _sine(pi.lower / 360).lower
    upper_sine = _sine(pi.upper / 360).upper
    radius_km = Fraction("6371.0088")
    factor = radius_km**2 / 90
    return _outward(factor * pi.lower * lower_sine, factor * pi.upper * upper_sine)
