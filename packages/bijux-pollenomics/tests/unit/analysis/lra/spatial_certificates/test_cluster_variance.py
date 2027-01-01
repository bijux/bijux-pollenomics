"""Check finite inclusion designs and nested covariance components."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.cluster_variance import (
    cluster_model_variance,
    design_total_variance,
    two_lake_model_variance,
)


def test_cluster_sample_design_has_exact_unbiased_total_variance() -> None:
    values = (F(1), F(3), F(2))
    assert (
        design_total_variance(
            values, (frozenset({0, 1}), frozenset({2})), (F(1, 2), F(1, 2))
        )
        == 4
    )
    with pytest.raises(ValueError, match="positive inclusion"):
        design_total_variance(values, (frozenset({0, 1}),), (F(1),))
    with pytest.raises(ValueError, match="sum to one"):
        design_total_variance(values, (frozenset({0, 1}), frozenset({2})), (F(0), F(0)))


def test_unequal_cluster_and_shared_regional_components() -> None:
    components = cluster_model_variance(
        (F(1, 3),) * 3, ("A", "A", "B"), F(1), F(1, 2), F(1, 4)
    )
    assert components == (F(1, 6), F(5, 36), F(1, 4))
    assert sum(components) == F(5, 9) > F(1, 3)
    equal = cluster_model_variance(
        (F(1, 4),) * 4, ("A", "A", "B", "B"), F(1), F(1, 2), F(0)
    )
    assert sum(equal) == F(3, 8)  # (1 + (2-1)ρ)/4
    # An admissible two-unit negative-correlation model has variance 1/4,
    # below the independent value 1/2; it is outside the nested-positive model.
    negative = two_lake_model_variance((F(1, 2), F(1, 2)), (F(1), F(1)), F(-1, 2))
    independent = two_lake_model_variance((F(1, 2), F(1, 2)), (F(1), F(1)), F(0))
    assert negative == F(1, 4) < independent == F(1, 2)
    with pytest.raises(ValueError, match="positive semidefinite"):
        two_lake_model_variance((F(1, 2), F(1, 2)), (F(1), F(1)), F(-2))
    with pytest.raises(ValueError, match="Variance components"):
        cluster_model_variance((F(1),), ("A",), F(1), F(-1, 2), F(0))
