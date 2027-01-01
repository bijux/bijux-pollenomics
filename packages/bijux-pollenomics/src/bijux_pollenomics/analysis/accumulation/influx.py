"""Joint concentration and dry-mass accumulation scenarios."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Period:
    """A paired concentration and rate on one declared temporal support."""

    concentration: Fraction
    dry_mass_rate: Fraction

    def influx(self) -> Fraction:
        """Return pollen grains per area and time on the declared support."""
        if (
            type(self.concentration) is not Fraction
            or self.concentration < 0
            or type(self.dry_mass_rate) is not Fraction
            or self.dry_mass_rate <= 0
        ):
            raise ValueError(
                "nonnegative concentration and positive dry-mass rate required"
            )
        return self.concentration * self.dry_mass_rate


def change_bounds(
    scenarios: tuple[tuple[Period, Period], ...],
) -> tuple[Fraction, Fraction]:
    """Return attained change bounds across nonempty paired joint scenarios."""
    if not scenarios or any(len(pair) != 2 for pair in scenarios):
        raise ValueError("a nonempty family of paired periods is required")
    changes = tuple(second.influx() - first.influx() for first, second in scenarios)
    return min(changes), max(changes)
