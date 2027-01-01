"""Exact finite-sector controls for directional deposition averaging."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Sector:
    """Joint cover and response on one sector of an annulus.

    ``weight`` is the angular probability mass, cover is a fraction and
    response is nonnegative. All values belong to the same joint scenario.
    """

    weight: Fraction
    cover: Fraction
    response: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                not isinstance(v, Fraction)
                for v in (self.weight, self.cover, self.response)
            )
            or self.weight <= 0
            or not 0 <= self.cover <= 1
            or self.response < 0
        ):
            raise ValueError(
                "positive exact weights, unit cover and nonnegative response required"
            )


@dataclass(frozen=True)
class Annulus:
    """One annulus with nonnegative radial mass and a complete angular law."""

    radial_mass: Fraction
    sectors: tuple[Sector, ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.radial_mass, Fraction)
            or self.radial_mass < 0
            or not self.sectors
            or any(not isinstance(s, Sector) for s in self.sectors)
            or sum((s.weight for s in self.sectors), Fraction()) != 1
        ):
            raise ValueError(
                "nonnegative radial mass and complete sector weights required"
            )


@dataclass(frozen=True)
class DirectionalComparison:
    """Joint and separately averaged masses, with squared error bound."""

    joint: Fraction
    separate: Fraction
    difference: Fraction
    squared_bound: Fraction


def compare_angular_means(annuli: tuple[Annulus, ...]) -> DirectionalComparison:
    """Compare joint and separately averaged responses on the same radial support.

    The squared bound is the product of the radial-weighted sums of angular
    variances; Cauchy–Schwarz applies both within and across annuli. It does not
    establish an inverse error or any historical directional wind field.
    """
    if not annuli or any(not isinstance(annulus, Annulus) for annulus in annuli):
        raise ValueError("at least one complete annulus is required")
    joint = separate = cover_variation = response_variation = Fraction()
    for annulus in annuli:
        mean_cover = sum((s.weight * s.cover for s in annulus.sectors), Fraction())
        mean_response = sum(
            (s.weight * s.response for s in annulus.sectors), Fraction()
        )
        mean_product = sum(
            (s.weight * s.cover * s.response for s in annulus.sectors), Fraction()
        )
        joint += annulus.radial_mass * mean_product
        separate += annulus.radial_mass * mean_cover * mean_response
        cover_variation += annulus.radial_mass * sum(
            (s.weight * (s.cover - mean_cover) ** 2 for s in annulus.sectors),
            Fraction(),
        )
        response_variation += annulus.radial_mass * sum(
            (s.weight * (s.response - mean_response) ** 2 for s in annulus.sectors),
            Fraction(),
        )
    return DirectionalComparison(
        joint, separate, joint - separate, cover_variation * response_variation
    )
