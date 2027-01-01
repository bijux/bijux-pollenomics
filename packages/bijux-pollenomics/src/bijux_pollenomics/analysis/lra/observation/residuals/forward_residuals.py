"""Taxon-resolved fitted-pollen residuals on an explicitly matched support."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class ResidualInput:
    """An admitted synthetic or source-qualified fitted comparison.

    Model and observation must already share taxon, sample, background,
    geometry and time support. The identity strings record caller assertions;
    they do not independently authenticate the underlying evidence.
    """

    sample_id: str
    background_id: str
    geometry_id: str
    window_id: str
    taxa: tuple[str, ...]
    counts: tuple[int, ...]
    predicted: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        identities = (
            self.sample_id,
            self.background_id,
            self.geometry_id,
            self.window_id,
        )
        if (
            any(not isinstance(value, str) or not value.strip() for value in identities)
            or not self.taxa
            or any(
                not isinstance(taxon, str) or not taxon.strip() for taxon in self.taxa
            )
            or len(set(self.taxa)) != len(self.taxa)
            or len(self.counts) != len(self.taxa)
            or len(self.predicted) != len(self.taxa)
            or any(type(count) is not int or count < 0 for count in self.counts)
            or sum(self.counts) <= 0
            or any(not isinstance(p, Fraction) or p < 0 for p in self.predicted)
            or sum(self.predicted, Fraction(0)) != 1
        ):
            raise ValueError(
                "matched identities, nonzero counts and a closed prediction are required"
            )

    @property
    def effort(self) -> int:
        """Return the admitted count total, not an inferred source denominator."""
        return sum(self.counts)

    @property
    def signed(self) -> tuple[Fraction, ...]:
        """Return prediction minus observed proportion on each named taxon."""
        return tuple(
            p - Fraction(count, self.effort)
            for p, count in zip(self.predicted, self.counts, strict=True)
        )

    @property
    def total_variation(self) -> Fraction:
        """Return half the summed absolute residual, not predictive validity."""
        return sum((abs(value) for value in self.signed), Fraction(0)) / 2

    def group_signed(self, group: tuple[str, ...]) -> Fraction:
        """Sum signed residuals for a declared, nonempty exact taxon subset."""
        if (
            not group
            or len(set(group)) != len(group)
            or any(taxon not in self.taxa for taxon in group)
        ):
            raise ValueError(
                "indicator taxa must be distinct members of the matched axis"
            )
        return sum(
            (
                value
                for taxon, value in zip(self.taxa, self.signed, strict=True)
                if taxon in group
            ),
            Fraction(0),
        )
