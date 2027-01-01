"""Joint two-layer dry-mass and age-depth bounds on a synthetic core."""

from dataclasses import dataclass
from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


@dataclass(frozen=True, slots=True)
class DensityFamily:
    """Two unit-depth layers with common density bounds and a total-mass control."""

    density: Interval
    total_mass: Fraction
    age_per_mass: Fraction

    def __post_init__(self) -> None:
        if (
            self.density.lower <= 0
            or type(self.total_mass) is not Fraction
            or type(self.age_per_mass) is not Fraction
            or self.age_per_mass <= 0
            or not 2 * self.density.lower <= self.total_mass <= 2 * self.density.upper
        ):
            raise ValueError(
                "positive densities and a compatible joint mass control are required"
            )

    @property
    def first_density(self) -> Interval:
        """Sharp first-layer density range satisfying the shared total control."""
        return Interval(
            max(self.density.lower, self.total_mass - self.density.upper),
            min(self.density.upper, self.total_mass - self.density.lower),
        )

    @property
    def event_age(self) -> Interval:
        """Sharp age range at depth one, relative to surface age zero."""
        interval = self.first_density
        return Interval(
            interval.lower * self.age_per_mass, interval.upper * self.age_per_mass
        )

    def layers(self, first: Fraction) -> tuple[Fraction, Fraction]:
        """Return an attaining joint density pair for an admitted first layer."""
        if (
            type(first) is not Fraction
            or not self.first_density.lower <= first <= self.first_density.upper
        ):
            raise ValueError("first density is outside the jointly admitted family")
        return first, self.total_mass - first

    def constant_density_error(self, reference: Fraction) -> Fraction:
        """Sharp maximum depth-one age error under a control-consistent reference."""
        if (
            type(reference) is not Fraction
            or reference <= 0
            or 2 * reference != self.total_mass
        ):
            raise ValueError(
                "reference density must be positive and match the total control"
            )
        target = reference * self.age_per_mass
        ages = self.event_age
        return max(abs(ages.lower - target), abs(ages.upper - target))
