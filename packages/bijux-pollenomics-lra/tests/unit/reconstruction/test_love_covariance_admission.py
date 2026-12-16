"""Explicit status, fraction and support boundaries for conditioned LOVE draws."""

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.composition import (
    close_love_cover,
    condition_love_cover,
    conditioned_draw_covariance,
)


def test_unknown_status_cannot_silently_remove_a_draw() -> None:
    cover = np.array([[[0.25, 0.75]], [[0.5, 0.5]]])
    status = np.array([["valid"], ["vlaid"]])
    before = cover.copy()
    with pytest.raises(ValidationError, match="Unknown LOVE covariance draw status"):
        conditioned_draw_covariance(cover, status, ["a", "b"])
    np.testing.assert_array_equal(cover, before)


@pytest.mark.parametrize(
    "bad", [-0.2, 1.2, np.nextafter(0.0, -1.0), np.nextafter(1.0, 2.0)]
)
def test_valid_status_cannot_admit_out_of_domain_fraction(bad: float) -> None:
    cover = np.array([[[0.25, 0.75]], [[bad, 0.5]]])
    with pytest.raises(ValidationError, match="fractions in"):
        conditioned_draw_covariance(cover, np.full((2, 1), "valid"), ["a", "b"])


def test_partial_components_and_recognized_missing_statuses_remain_supported() -> None:
    values = np.array([[[0.25]], [[0.5]], [[np.nan]], [[np.nan]]])
    status = np.array([["valid"], ["valid"], ["zero_positive_mass"], ["nonfinite"]])
    result = conditioned_draw_covariance(values, status, ["one-taxonomic-axis"])
    assert result.iloc[0].valid_draws == 2
    assert result.iloc[0].covariance == 0.03125
    assert result.iloc[0].covariance_status == "estimated"


@pytest.mark.parametrize("helper", [condition_love_cover, close_love_cover])
@pytest.mark.parametrize(
    "mask",
    [
        np.array([1, 0]),
        np.array([1.0, 0.0]),
        np.array([True]),
        np.array([[True, False]]),
    ],
)
def test_ambiguous_or_misaligned_ring_masks_are_refused(
    helper, mask: np.ndarray
) -> None:
    samples = np.array([[[1.0, 1.0], [2.0, 1.0]]])
    with pytest.raises(ValidationError, match="Boolean mask"):
        helper(samples, mask)


def test_both_helpers_use_same_boolean_ring_support() -> None:
    samples = np.array([[[1.0, 1.0], [2.0, 1.0]]])
    original = samples.copy()
    mask = np.array([True, False])
    direct = close_love_cover(samples, mask)
    conditioned, status = condition_love_cover(samples, mask)
    np.testing.assert_array_equal(direct, conditioned)
    assert status.tolist() == [["valid", "unsupported"]]
    np.testing.assert_array_equal(samples, original)


def test_unsupported_ring_cannot_mix_with_available_draws() -> None:
    cover = np.array([[[0.25, 0.75]], [[np.nan, np.nan]]])
    status = np.array([["valid"], ["unsupported"]])
    with pytest.raises(ValidationError, match="support must be consistent"):
        conditioned_draw_covariance(cover, status, ["a", "b"])


def test_float32_partial_axes_remain_accepted() -> None:
    rng = np.random.default_rng(918)
    cover = rng.random((2, 1, 31)).astype(np.float32)
    cover /= cover.sum(axis=2, keepdims=True)
    result = conditioned_draw_covariance(
        cover, np.full((2, 1), "valid"), [f"taxon_{i}" for i in range(31)]
    )
    assert (result.covariance_status == "estimated").all()
