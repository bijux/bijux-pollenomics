"""Local synthetic radiocarbon likelihood and rate controls."""

import pytest

from bijux_pollenomics.analysis.chronology.calibration_plateau import (
    local_age_scale,
    local_mean,
    relative_likelihood,
    synthetic_likelihood_svg,
)


def test_quadratic_branches_and_regular_control() -> None:
    assert local_mean(-1, 1, 2) == local_mean(1, 1, 2) == 1
    assert relative_likelihood(-1, 1, 0.25, 1, 2) == 1
    assert relative_likelihood(1, 1, 0.25, 1, 2) == 1
    assert relative_likelihood(-1, 1, 0.25, 1, 1) < 1e-10
    assert relative_likelihood(1, 1, 0.25, 1, 1) == 1


def test_noise_and_replicate_rates_are_not_confused() -> None:
    assert local_age_scale(1, 16, 1, 2) == pytest.approx(0.5)
    assert local_age_scale(0.25, 1, 1, 2) == pytest.approx(0.5)
    assert local_age_scale(1, 16, 1, 1) == pytest.approx(0.25)


def test_domain_refusals_and_reproducible_figure() -> None:
    with pytest.raises(ValueError):
        local_age_scale(0, 1, 1, 2)
    with pytest.raises(ValueError):
        local_mean(1, 0, 2)
    with pytest.raises(ValueError):
        relative_likelihood(1, 1, float("nan"), 1, 2)
    svg = synthetic_likelihood_svg()
    assert svg.startswith("<svg ")
    assert "polyline" in svg
    assert svg == synthetic_likelihood_svg()
