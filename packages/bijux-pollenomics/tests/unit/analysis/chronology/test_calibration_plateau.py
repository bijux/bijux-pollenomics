"""Local synthetic radiocarbon likelihood and rate controls."""

from decimal import Decimal, localcontext
from math import exp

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


def test_unattainable_observation_is_not_scaled_to_model_maximum() -> None:
    best = relative_likelihood(0, -1, 0.25, 1, 2)
    assert best == pytest.approx(exp(-8))
    assert 0 < relative_likelihood(1, -1, 0.25, 1, 2) < best < 1
    assert relative_likelihood(-1, -1, 0.25, 1, 2) == relative_likelihood(
        1, -1, 0.25, 1, 2
    )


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


def test_likelihood_avoids_intermediate_overflow_and_underflow() -> None:
    assert relative_likelihood(-1e308, 1e308, 1e308, 1.0, 1) == pytest.approx(exp(-2))
    assert relative_likelihood(-1.0, 1.0, 1.0, 1.0, 1) == pytest.approx(exp(-2))
    assert local_mean(1e-200, 1e200, 2) == pytest.approx(1e-200, rel=1e-14, abs=0)
    assert local_mean(1e200, 1e-200, 2) == pytest.approx(1e200, rel=1e-14)
    assert relative_likelihood(1e-200, 1e-200, 1e-200, 1e200, 2) == pytest.approx(1)
    assert relative_likelihood(0.0, 1.0, 5e-324, 1.0, 1) == 0.0
    with pytest.raises(ValueError, match="numerical range"):
        local_mean(1e-200, 1.0, 2)
    with pytest.raises(ValueError, match="order"):
        local_mean(1.0, 1.0, 1025)


@pytest.mark.parametrize(
    ("noise", "replicates", "coefficient", "order"),
    [(1e308, 4, 1e308, 1), (5e-324, 4, 5e-324, 1), (1e-200, 16, 1e-100, 2)],
)
def test_age_scale_against_decimal_reference(
    noise: float, replicates: int, coefficient: float, order: int
) -> None:
    with localcontext() as context:
        context.prec = 100
        ratio = Decimal.from_float(noise) / Decimal.from_float(coefficient)
        reference = (ratio / Decimal(replicates).sqrt()) ** (Decimal(1) / order)
    assert local_age_scale(noise, replicates, coefficient, order) == pytest.approx(
        float(reference), rel=2e-13, abs=0
    )


def test_unrepresentable_age_scales_are_refused() -> None:
    with pytest.raises(ValueError, match="numerical range"):
        local_age_scale(1e308, 1, 1e-308, 1)
    with pytest.raises(ValueError, match="numerical range"):
        local_age_scale(1e-308, 1, 1e308, 1)
