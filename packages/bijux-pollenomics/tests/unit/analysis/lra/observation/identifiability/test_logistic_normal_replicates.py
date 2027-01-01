from fractions import Fraction

import pytest

from bijux_pollenomics.analysis.lra.observation.identifiability.logistic_normal_replicates import (
    count_law,
    numerical_pair_moment,
    shared_pair_law,
)


def test_shared_pair_identifies_variance_but_independent_grains_do_not():
    baseline = Fraction(1, 4)
    overdispersed = Fraction(3, 8)
    assert shared_pair_law(baseline) == (baseline,) * 4
    assert shared_pair_law(overdispersed) == (
        overdispersed,
        Fraction(1, 8),
        Fraction(1, 8),
        overdispersed,
    )
    assert count_law(overdispersed) == (overdispersed, Fraction(1, 4), overdispersed)
    assert numerical_pair_moment(0.0) == 0.25
    assert 0.25 < numerical_pair_moment(1.0) < numerical_pair_moment(2.0) < 0.5


def test_unattainable_moments_and_invalid_variances_are_rejected():
    for q in (Fraction(0), Fraction(1, 2), Fraction(2, 3)):
        with pytest.raises(ValueError):
            shared_pair_law(q)
    for sigma in (-1.0, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            numerical_pair_moment(sigma)
