"""Exact moments for a declared finite-volume Poisson count model.

The caller must independently qualify volume measurement, conditional Poisson
counts and a common intensity. These assumptions are not inferred from moments.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class VolumeAtom:
    """One exactly represented volume and probability in a finite model."""

    volume: Fraction
    probability: Fraction

    def __post_init__(self) -> None:
        if type(self.volume) is not Fraction or self.volume < 0:
            raise ValueError("volume must be a nonnegative exact fraction")
        if type(self.probability) is not Fraction or self.probability < 0:
            raise ValueError("probability must be a nonnegative exact fraction")


@dataclass(frozen=True)
class CountMoments:
    """Represented volume and conditional-Poisson count moments."""

    mean_volume: Fraction
    volume_variance: Fraction
    mean_count: Fraction
    count_variance: Fraction


def poisson_volume_moments(
    intensity: Fraction, atoms: tuple[VolumeAtom, ...]
) -> CountMoments:
    """Evaluate total expectation and variance for N | V ~ Poisson(intensity*V)."""
    if type(intensity) is not Fraction or intensity < 0:
        raise ValueError("intensity must be a nonnegative exact fraction")
    if not atoms or sum((atom.probability for atom in atoms), Fraction(0)) != 1:
        raise ValueError("finite volume probabilities must sum to one")
    mean_volume = sum((atom.probability * atom.volume for atom in atoms), Fraction(0))
    volume_variance = sum(
        (atom.probability * (atom.volume - mean_volume) ** 2 for atom in atoms),
        Fraction(0),
    )
    mean_count = intensity * mean_volume
    return CountMoments(
        mean_volume,
        volume_variance,
        mean_count,
        mean_count + intensity**2 * volume_variance,
    )


def intensity_from_exact_volume_mean(
    *, mean_count: Fraction, mean_volume: Fraction
) -> Fraction:
    """Identify intensity only when the measured mean volume is positive."""
    if (
        type(mean_count) is not Fraction
        or type(mean_volume) is not Fraction
        or mean_count < 0
        or mean_volume <= 0
    ):
        raise ValueError("count mean must be nonnegative and volume mean positive")
    return mean_count / mean_volume
