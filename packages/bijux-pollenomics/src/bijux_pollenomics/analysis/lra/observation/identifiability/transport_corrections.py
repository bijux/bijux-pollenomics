"""Finite normalized regional/local transport-correction symmetries."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class CoupledResponse:
    """Two-taxon common cover/PPE and source-specific correction ratios."""

    cover: Fraction
    ppe: Fraction
    regional: Fraction
    local: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                type(x) is not Fraction
                for x in (self.cover, self.ppe, self.regional, self.local)
            )
            or not 0 < self.cover < 1
            or min(self.ppe, self.regional, self.local) <= 0
        ):
            raise ValueError(
                "interior cover and positive exact response ratios are required"
            )

    def fractions(self) -> tuple[Fraction, Fraction]:
        """Return regional and local normalized first-taxon probabilities."""

        def response(correction: Fraction) -> Fraction:
            numerator = self.cover * self.ppe * correction
            return numerator / (numerator + 1 - self.cover)

        return response(self.regional), response(self.local)

    def transform(
        self, cover_odds_scale: Fraction, ppe_scale: Fraction
    ) -> "CoupledResponse":
        """Apply both positive global symmetries while preserving probabilities."""
        if any(
            type(x) is not Fraction or x <= 0 for x in (cover_odds_scale, ppe_scale)
        ):
            raise ValueError("positive exact symmetry scales are required")
        odds = self.cover / (1 - self.cover) * cover_odds_scale
        factor = cover_odds_scale * ppe_scale
        return CoupledResponse(
            odds / (1 + odds),
            self.ppe * ppe_scale,
            self.regional / factor,
            self.local / factor,
        )


def identify_from_calibration(
    regional_fraction: Fraction,
    local_fraction: Fraction,
    ppe: Fraction,
    regional_correction: Fraction,
) -> CoupledResponse:
    """Identify this two-source model when PPE and regional correction are known."""
    if (
        any(
            type(x) is not Fraction
            for x in (regional_fraction, local_fraction, ppe, regional_correction)
        )
        or not 0 < regional_fraction < 1
        or not 0 < local_fraction < 1
        or min(ppe, regional_correction) <= 0
    ):
        raise ValueError(
            "interior exact probabilities and positive calibrations required"
        )
    regional_odds = regional_fraction / (1 - regional_fraction)
    local_odds = local_fraction / (1 - local_fraction)
    cover_odds = regional_odds / (ppe * regional_correction)
    return CoupledResponse(
        cover_odds / (1 + cover_odds),
        ppe,
        regional_correction,
        local_odds / (ppe * cover_odds),
    )
