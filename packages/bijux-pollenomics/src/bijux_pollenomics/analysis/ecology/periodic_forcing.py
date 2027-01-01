"""A contracting two-season ecological model with an exact periodic mean."""

from dataclasses import dataclass
from fractions import Fraction
from math import exp, expm1, isfinite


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
        if not all(isfinite(value) and value > 0 for value in values):
            raise ValueError("season parameters exceed the numerical domain")
        return values

    def period_map(self, initial: float) -> float:
        """Numerically evaluate one cycle for an admitted initial fraction."""
        if not isfinite(initial) or not 0 <= initial <= 1:
            raise ValueError("initial fraction must be finite and within [0,1]")
        a, b = self._season_exponents()
        first = initial * exp(-a) + float(self.target_a) * -expm1(-a)
        return first * exp(-b) + float(self.target_b) * -expm1(-b)

    def periodic_initial(self) -> float:
        """Numerically evaluate the unique fixed point of the period map."""
        a, b = self._season_exponents()
        numerator = float(self.target_a) * -expm1(-a) * exp(-b) + float(
            self.target_b
        ) * -expm1(-b)
        return numerator / -expm1(-(a + b))
