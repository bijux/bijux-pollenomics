"""Exact controls for conditional cemetery sampling."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.genetics.cemetery_sampling import (
    cluster_variance,
    independent_ht_variance,
)


def test_cluster_variance_and_variance_equivalent_lower_bound() -> None:
    mean = F(1, 2)
    assert cluster_variance(mean, F(1, 16), 2, 2) == F(5, 64)
    assert mean * (1 - mean) / cluster_variance(mean, F(1, 16), 2, 2) == F(16, 5)
    assert cluster_variance(mean, F(0), 2, 2) == F(1, 16)
    assert cluster_variance(mean, F(1, 16), 4, 2) == F(5, 128)
    assert cluster_variance(mean, F(1, 16), 2, 1000) > F(1, 32)
    with pytest.raises(ValueError):
        cluster_variance(mean, F(-1), 2, 2)
    with pytest.raises(ValueError):
        cluster_variance(mean, F(1, 16), 0, 2)


def test_unequal_inclusion_and_zero_support() -> None:
    assert independent_ht_variance(F(1, 2), (F(1), F(1, 2))) == F(1, 4)
    assert independent_ht_variance(F(1, 2), (F(1), F(1))) == F(1, 8)
    with pytest.raises(ValueError, match="positive"):
        independent_ht_variance(F(1, 2), (F(1), F(0)))
