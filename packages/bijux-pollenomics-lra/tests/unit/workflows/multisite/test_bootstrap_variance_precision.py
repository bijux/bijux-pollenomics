"""Characterize precision of the historical multisite bootstrap variance."""

from fractions import Fraction

import numpy as np
import pytest

from bijux_pollenomics_lra import run_reveals_multisite
from bijux_pollenomics_lra.models.publication import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
)
from bijux_pollenomics_lra.models.results import MultisiteRevealsResult


def _constant_deposition(*_args: object, stable_peatland: bool) -> np.ndarray:
    """Keep geometry fixed while checking the historical profile selection."""
    assert stable_peatland is False
    return np.ones(2)


def _run(second_count: int) -> MultisiteRevealsResult:
    """Run two equal-geometry sites with explicitly alternating site draws."""
    inputs = MultisiteRevealsInput(
        site_ids=("first", "second"),
        bin_ids=("recent",),
        taxon_ids=("a", "b"),
        counts=np.array([[[100_000_000, 100_000_000]], [[second_count, 100_000_000]]]),
        availability=np.ones((2, 1), dtype=bool),
        basin_radius_m=np.full((2, 1), 25.0),
        basin_type=np.full((2, 1), "peatland"),
        bin_bounds_bp=np.array([[0.0, 100.0]]),
        ppe=np.ones(2),
        ppe_covariance=np.zeros((2, 2)),
        fall_speed_m_s=np.array([0.02, 0.02]),
    )
    return run_reveals_multisite(
        inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices={"recent": np.tile([[0, 0], [1, 1]], (500, 1))},
    )


def _exact_draw_variance(values: np.ndarray) -> Fraction:
    """Calculate sample variance exactly for the binary64 draws we received."""
    values_exact = [Fraction.from_float(float(value)) for value in values]
    mean = sum(values_exact, Fraction(0)) / len(values_exact)
    return sum(((value - mean) ** 2 for value in values_exact), Fraction(0)) / (
        len(values_exact) - 1
    )


def test_near_equal_site_draws_expose_source_variance_cancellation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The source variance can disagree with the retained draw variation."""
    if np.finfo(np.float64).nmant != 52:
        pytest.skip("Control requires IEEE binary64 precision")
    monkeypatch.setattr(
        "bijux_pollenomics_lra.workflows.multisite.publication_deposition",
        _constant_deposition,
    )
    result = _run(100_000_001)
    repeated = _run(100_000_001)
    draws = result.regional_cover_draws["recent"]
    np.testing.assert_array_equal(draws, repeated.regional_cover_draws["recent"])
    assert draws.shape == (1000, 2)
    assert result.manifest.parameters["units"]["cover"] == "fraction"
    assert result.manifest.parameters["units"]["standard_error"] == "fraction"
    np.testing.assert_allclose(draws.sum(axis=1), 1, atol=1e-15, rtol=0)
    centered_variance = [_exact_draw_variance(draws[:, i]) for i in range(2)]
    assert all(value > 0 for value in centered_variance)
    source_variance = result.standard_error.loc["recent"].to_numpy() ** 2
    assert source_variance[1] == 0
    assert source_variance[0] > 100 * float(centered_variance[0])
    assert float(centered_variance[1]) == pytest.approx(1.564064e-18, rel=1e-5)


def test_identical_site_draws_have_no_observed_variation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Identical input sites give a constant draw and zero source variance."""
    monkeypatch.setattr(
        "bijux_pollenomics_lra.workflows.multisite.publication_deposition",
        _constant_deposition,
    )
    result = _run(100_000_000)
    draws = result.regional_cover_draws["recent"]
    np.testing.assert_array_equal(draws, np.full((1000, 2), 0.5))
    assert _exact_draw_variance(draws[:, 0]) == 0
    np.testing.assert_array_equal(result.standard_error.loc["recent"], [0, 0])
