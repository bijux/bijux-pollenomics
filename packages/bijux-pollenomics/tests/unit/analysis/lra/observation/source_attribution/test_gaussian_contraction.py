from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.source_attribution.gaussian_contraction import (
    posterior_variance,
    shared_noise_variance,
    uncertainty_svg,
)


def test_informative_receivers_and_null_direction() -> None:
    prior = (Q(1), Q(1))
    observations = ((0, Q(1)),) * 4
    assert posterior_variance(prior, (Q(1), Q(0)), ()) == 1
    assert posterior_variance(prior, (Q(1), Q(0)), observations) == Q(1, 5)
    assert posterior_variance(prior, (Q(0), Q(1)), observations) == 1
    assert posterior_variance(prior, (Q(1), Q(1)), observations) == Q(6, 5)
    assert posterior_variance(prior, (Q(1), Q(1)), observations + ((1, Q(1)),)) == Q(
        7, 10
    )


def test_misspecified_shared_noise_is_overconfident() -> None:
    assert shared_noise_variance(0) == 1
    assert shared_noise_variance(4) == Q(1, 2)
    assert posterior_variance((Q(1), Q(1)), (Q(1), Q(0)), ((0, Q(1)),) * 4) == Q(1, 5)
    assert "shared noise" in uncertainty_svg()


def test_invalid_variances_and_receivers_are_rejected() -> None:
    with pytest.raises(ValueError):
        posterior_variance((Q(0), Q(1)), (Q(1), Q(0)), ())
    with pytest.raises(ValueError):
        posterior_variance((Q(1), Q(1)), (Q(1), Q(0)), ((0, Q(0)),))
    with pytest.raises(ValueError):
        posterior_variance((Q(1), Q(1)), (Q(1), Q(0)), ((2, Q(1)),))
    with pytest.raises(ValueError):
        shared_noise_variance(-1)
