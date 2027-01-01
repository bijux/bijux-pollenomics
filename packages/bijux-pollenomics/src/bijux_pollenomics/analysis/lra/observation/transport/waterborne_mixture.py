"""Conditional taxon-panel mixtures of airborne and additional water input."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Panel:
    """One named taxon axis with nonnegative airborne input amounts."""

    taxa: tuple[str, ...]
    airborne: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        if (
            not self.taxa
            or len(self.taxa) != len(self.airborne)
            or any(
                not isinstance(name, str) or not name or name != name.strip()
                for name in self.taxa
            )
            or len(set(self.taxa)) != len(self.taxa)
            or any(type(value) is not Fraction or value < 0 for value in self.airborne)
            or sum(self.airborne, Fraction(0)) <= 0
        ):
            raise ValueError(
                "distinct taxa and positive exact airborne total are required"
            )

    def mixture(
        self, flux: Fraction, water_profile: tuple[Fraction, ...] | None
    ) -> tuple[Fraction, ...]:
        """Return normalized panel fractions under an explicit nonnegative flux."""
        if type(flux) is not Fraction or flux < 0:
            raise ValueError("water flux must be nonnegative and exact")
        if water_profile is None:
            if flux != 0:
                raise ValueError("a positive water flux requires a known panel profile")
            water_profile = (Fraction(0),) * len(self.taxa)
        elif (
            len(water_profile) != len(self.taxa)
            or any(type(x) is not Fraction or x < 0 for x in water_profile)
            or sum(water_profile, Fraction(0)) != 1
        ):
            raise ValueError(
                "water profile must be nonnegative and close on the same panel"
            )
        total = sum(self.airborne, Fraction(0)) + flux
        return tuple(
            (air + flux * water) / total
            for air, water in zip(self.airborne, water_profile, strict=True)
        )

    def first_equal_flux(
        self, first: str, second: str, water_profile: tuple[Fraction, ...]
    ) -> Fraction | None:
        """Return first nonnegative flux at equal taxon fractions, if any."""
        self.mixture(Fraction(0), water_profile)  # validate the complete shared panel
        if first == second or first not in self.taxa or second not in self.taxa:
            raise ValueError("two distinct named taxa on the panel are required")
        i, j = self.taxa.index(first), self.taxa.index(second)
        intercept = self.airborne[i] - self.airborne[j]
        slope = water_profile[i] - water_profile[j]
        if intercept == 0:
            return Fraction(0)
        if slope == 0:
            return None
        root = -intercept / slope
        return root if root >= 0 else None
