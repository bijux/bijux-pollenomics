"""Exact first-order confounding and second-order response controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.source_attribution.geometry_response import (
    compare_changes,
)


def test_curvature_separates_fixed_paths_but_not_free_nuisance() -> None:
    result = compare_changes(F(1, 4), F(1), F(1, 4))
    assert result.geometry_response - result.vegetation_response == F(1, 16)
    assert result.geometry_response == result.compensated_response
    assert result.compensated_vegetation == F(5, 16)
    for n in (4, 8, 16):
        step = F(1, n)
        result = compare_changes(step, F(1), F(1, 4))
        assert result.geometry_response - result.vegetation_response == step**2


def test_zero_curvature_and_active_domain_boundaries() -> None:
    result = compare_changes(F(1, 4), F(0), F(0))
    assert (
        result.geometry_response
        == result.vegetation_response
        == result.compensated_response
    )
    assert compare_changes(F(0), F(1), F(1, 2)).geometry_response == F(1, 2)
    with pytest.raises(ValueError):
        compare_changes(F(-1, 4), F(1), F(0))
    with pytest.raises(ValueError):
        compare_changes(F(1, 3), F(1), F(0))
