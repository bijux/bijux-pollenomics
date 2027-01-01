"""Finite marker-age mixtures on a declared single sediment-depth support."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import comb


@dataclass(frozen=True)
class MarkerMixture:
    """Two marker-age classes and in-situ/redeposited component laws.

    This is a conditional finite model, not a determination that a core has
    been reworked. Depth units and age-class definitions are source supplied.
    """

    depth_lower: Fraction
    depth_upper: Fraction
    age_classes: tuple[str, str]
    in_situ_older: Fraction
    redeposited_older: Fraction
    redeposited_fraction: Fraction
    source_id: str
    core_id: str
    depth_unit: str
    age_definition: str
    sampling_unit: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.depth_lower, Fraction)
            or not isinstance(self.depth_upper, Fraction)
            or self.depth_lower >= self.depth_upper
            or len(self.age_classes) != 2
            or not all(
                isinstance(name, str) and name.strip() for name in self.age_classes
            )
            or any(
                not isinstance(value, str) or not value.strip()
                for value in (
                    self.source_id,
                    self.core_id,
                    self.depth_unit,
                    self.age_definition,
                    self.sampling_unit,
                )
            )
            or self.age_classes[0] == self.age_classes[1]
            or any(
                not isinstance(value, Fraction) or not 0 <= value <= 1
                for value in (
                    self.in_situ_older,
                    self.redeposited_older,
                    self.redeposited_fraction,
                )
            )
        ):
            raise ValueError("invalid depth support, age axis or mixture probability")

    @property
    def observed_older_probability(self) -> Fraction:
        """Marginal older-class probability under the declared mixture."""
        r = self.redeposited_fraction
        return (1 - r) * self.in_situ_older + r * self.redeposited_older

    def sample_law(self, count: int) -> tuple[Fraction, ...]:
        """Complete older-class count law for independent markers at this support."""
        if type(count) is not int or not 1 <= count <= 100:
            raise ValueError("marker count must be an integer from one through 100")
        p = self.observed_older_probability
        return tuple(
            comb(count, j) * p**j * (1 - p) ** (count - j) for j in range(count + 1)
        )


def separation(first: MarkerMixture, second: MarkerMixture, *, count: int) -> Fraction:
    """Exact total-variation separation for matching source/depth axes."""
    if (
        first.depth_lower,
        first.depth_upper,
        first.age_classes,
        first.source_id,
        first.core_id,
        first.depth_unit,
        first.age_definition,
        first.sampling_unit,
    ) != (
        second.depth_lower,
        second.depth_upper,
        second.age_classes,
        second.source_id,
        second.core_id,
        second.depth_unit,
        second.age_definition,
        second.sampling_unit,
    ):
        raise ValueError("marker depth and age axes must agree")
    left, right = first.sample_law(count), second.sample_law(count)
    return sum((abs(a - b) for a, b in zip(left, right, strict=True)), Fraction(0)) / 2
