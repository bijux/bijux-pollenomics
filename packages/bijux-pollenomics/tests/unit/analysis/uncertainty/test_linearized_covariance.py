from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.linearized_covariance import (
    contrast_variance,
)


def test_cross_covariance_changes_variance_and_singular_case_is_valid():
    assert contrast_variance(Q(1), Q(1), Q(1, 2), Q(1), Q(1)) == 3
    assert contrast_variance(Q(1), Q(1), Q(-1, 2), Q(1), Q(1)) == 1
    assert contrast_variance(Q(1), Q(1), Q(0), Q(1), Q(1)) == 2
    assert contrast_variance(Q(1), Q(1), Q(-1), Q(1), Q(1)) == 0


def test_non_psd_covariance_is_refused():
    with pytest.raises(ValueError):
        contrast_variance(Q(1), Q(1), Q(2), Q(1), Q(1))
    with pytest.raises(ValueError):
        contrast_variance(Q(-1), Q(1), Q(0), Q(1), Q(1))
