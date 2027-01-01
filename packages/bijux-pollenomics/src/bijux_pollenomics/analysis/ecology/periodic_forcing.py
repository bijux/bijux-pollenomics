"""A contracting two-season ecological model with an exact periodic mean."""

from dataclasses import dataclass
from fractions import Fraction
from math import exp, expm1, isfinite
from sys import float_info


def _convex_value(lower: float, upper: float, upper_weight: float) -> float:
    """Evaluate a convex combination and refuse numerical domain violations."""
    value = lower + (upper - lower) * upper_weight
    if not lower <= value <= upper:
        raise ValueError("seasonal flow exceeds the numerical invariant domain")
    return value


def _season_value(initial: float, target: float, exponent: float) -> float:
    if initial <= target:
        return _convex_value(initial, target, -expm1(-exponent))
    return _convex_value(target, initial, exp(-exponent))


@dataclass(frozen=True, slots=True)
class SeasonalModel:
    """Two constant seasonal targets for dx/dt = rate * (target - x)."""

    rate: Fraction
    duration_a: Fraction
    duration_b: Fraction
    target_a: Fraction
    target_b: Fraction

    def __post_init__(self) -> None:
        values = (
            self.rate,
            self.duration_a,
            self.duration_b,
            self.target_a,
            self.target_b,
        )
        if (
            any(type(value) is not Fraction for value in values)
            or min(self.rate, self.duration_a, self.duration_b) <= 0
            or not 0 <= self.target_a <= 1
            or not 0 <= self.target_b <= 1
        ):
            raise ValueError(
                "positive rational rate and durations and targets in [0,1] required"
            )

    @property
    def mean(self) -> Fraction:
        """Exact mean of the periodic orbit, not a numerical quadrature."""
        return (self.target_a * self.duration_a + self.target_b * self.duration_b) / (
            self.duration_a + self.duration_b
        )

    def _season_exponents(self) -> tuple[float, float]:
        try:
            values = (
                float(self.rate * self.duration_a),
                float(self.rate * self.duration_b),
            )
        except OverflowError as exc:
            raise ValueError("season parameters exceed the numerical domain") from exc
        if not all(isfinite(value) and value >= float_info.min for value in values):
            raise ValueError("season parameters exceed the numerical domain")
        return values

    def period_map(self, initial: float) -> float:
        """Numerically evaluate one cycle for an admitted initial fraction."""
        if not isfinite(initial) or not 0 <= initial <= 1:
            raise ValueError("initial fraction must be finite and within [0,1]")
        a, b = self._season_exponents()
        first = _season_value(initial, float(self.target_a), a)
        return _season_value(first, float(self.target_b), b)

    def periodic_initial(self) -> float:
        """Numerically evaluate the unique fixed point of the period map."""
        a, b = self._season_exponents()
        first_weight = -expm1(-a) * exp(-b)
        second_weight = -expm1(-b)
        total = first_weight + second_weight
        if not isfinite(total) or total <= 0:
            raise ValueError("season parameters exceed the numerical domain")
        first, second = float(self.target_a), float(self.target_b)
        if first <= second:
            return _convex_value(first, second, second_weight / total)
        return _convex_value(second, first, first_weight / total)
