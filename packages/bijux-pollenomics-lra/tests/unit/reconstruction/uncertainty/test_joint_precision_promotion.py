"""Pooling promotes narrow input arithmetic before reduction."""

from fractions import Fraction

import numpy as np
import pytest

from bijux_pollenomics_lra.reconstruction.uncertainty.joint_site_draws import (
    joint_site_cover_draws,
)


def test_binary16_site_draws_remain_distinct_after_pooling() -> None:
    counts = np.array([[1024, 1024], [1024, 1024]], dtype=np.float16)
    deposition = np.ones((2, 2), dtype=np.float16)
    ppe = np.ones((2, 2), dtype=np.float16)
    indices = np.array([[0, 1], [0, 1]])
    draws = np.stack([counts, counts]).astype(np.float16)
    draws[1, 0] = [1025, 1023]
    result = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        draws,
        ppe,
        taxon_measured=np.ones((2, 2), dtype=bool),
    )
    expected = np.array(
        [[0.5, 0.5], [float(Fraction(2049, 4096)), float(Fraction(2047, 4096))]]
    )
    np.testing.assert_array_equal(result.cover_draws, expected)
    assert result.standard_error[0] == pytest.approx(
        float(Fraction(1, 4096)) / np.sqrt(2)
    )
    variance = float(Fraction(1, 2 * 4096**2))
    np.testing.assert_array_equal(
        result.covariance, [[variance, -variance], [-variance, variance]]
    )
    assert result.covariance_status == "exact_stored_binary64"
    reversed_result = joint_site_cover_draws(
        counts,
        deposition,
        indices[:, ::-1],
        draws,
        ppe,
        taxon_measured=np.ones((2, 2), dtype=bool),
    )
    np.testing.assert_array_equal(reversed_result.cover_draws, expected)


def test_wider_joint_input_retains_its_calculation_dtype() -> None:
    if np.finfo(np.longdouble).eps >= np.finfo(np.float64).eps:
        pytest.skip("host longdouble has no extra precision")
    counts = np.array([[1024, 1024], [1024, 1024]], dtype=np.float16)
    deposition = np.ones((2, 2), dtype=np.longdouble)
    ppe = np.ones((2, 2), dtype=np.float16)
    indices = np.array([[0, 1], [0, 1]])
    draws = np.stack([counts, counts]).astype(np.float16)
    draws[1, 0] = [1025, 1023]
    result = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        draws,
        ppe,
        taxon_measured=np.ones((2, 2), dtype=bool),
    )
    assert result.cover_draws.dtype == np.dtype(np.longdouble)
    assert result.cover_draws[1, 0] == np.longdouble(2049) / np.longdouble(4096)
    assert result.covariance_status == "floating_point_unverified"
