"""Synthetic Poisson mixture controls with independent exact moments."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inputs.volume_mixture import (
    VolumeAtom,
    intensity_from_exact_volume_mean,
    poisson_volume_moments,
)


def test_fixed_and_variable_volume_moments_match_independent_second_moment() -> None:
    fixed = poisson_volume_moments(F(2), (VolumeAtom(F(2), F(1)),))
    assert (fixed.mean_count, fixed.count_variance) == (F(4), F(4))
    atoms = (VolumeAtom(F(1), F(1, 2)), VolumeAtom(F(3), F(1, 2)))
    varied = poisson_volume_moments(F(2), atoms)
    assert (varied.mean_volume, varied.volume_variance) == (F(2), F(1))
    assert (varied.mean_count, varied.count_variance) == (F(4), F(8))
    # Independently combine E[N²|V]=lambda*V+(lambda*V)².
    second = sum(
        (a.probability * (2 * a.volume + (2 * a.volume) ** 2) for a in atoms), F(0)
    )
    assert second - varied.mean_count**2 == varied.count_variance
    assert (
        intensity_from_exact_volume_mean(
            mean_count=varied.mean_count, mean_volume=varied.mean_volume
        )
        == 2
    )


def test_unobserved_volume_intensity_is_not_identified_by_count_law() -> None:
    first = poisson_volume_moments(F(1), (VolumeAtom(F(2), F(1)),))
    second = poisson_volume_moments(F(2), (VolumeAtom(F(1), F(1)),))
    assert first.mean_count == second.mean_count == 2
    assert first.count_variance == second.count_variance == 2
    # Both conditionals are Poisson(2), yet intensity and volume differ.
    assert first.mean_volume != second.mean_volume
    with pytest.raises(ValueError, match="volume mean positive"):
        intensity_from_exact_volume_mean(mean_count=F(0), mean_volume=F(0))


def test_invalid_law_and_intensity_are_refused() -> None:
    with pytest.raises(ValueError, match="sum to one"):
        poisson_volume_moments(F(1), (VolumeAtom(F(1), F(1, 2)),))
    with pytest.raises(ValueError, match="intensity"):
        poisson_volume_moments(F(-1), (VolumeAtom(F(1), F(1)),))
    with pytest.raises(ValueError, match="volume"):
        VolumeAtom(F(-1), F(1))
