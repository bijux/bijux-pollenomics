"""Synthetic exact spectral and nonlinear persistence controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.patch_threshold import (
    continuous_threshold,
    nonlinear_update,
    threshold,
)


def test_two_patch_spectral_threshold_and_sensitivity() -> None:
    assert threshold(((F(0), F(2)), (F(1, 8), F(0)))) == "below"
    assert threshold(((F(0), F(1)), (F(1), F(0)))) == "critical"
    assert threshold(((F(0), F(2)), (F(1), F(0)))) == "above"
    assert continuous_threshold(((F(0), F(1)), (F(1), F(0))), F(1), F(1)) == "critical"
    assert continuous_threshold(((F(0), F(1)), (F(1), F(0))), F(1), F(2)) == "below"


def test_disconnected_and_boundary_cases() -> None:
    assert threshold(((F(1), F(0)), (F(0), F(1, 2)))) == "critical"
    assert threshold(((F(1, 2), F(0)), (F(0), F(2)))) == "above"
    assert threshold(((F(1, 2), F(0)), (F(0), F(1, 2)))) == "below"
    with pytest.raises(ValueError):
        threshold(((F(-1), F(0)), (F(0), F(1))))
    with pytest.raises(ValueError):
        continuous_threshold(((F(-1), F(0)), (F(0), F(1))), F(0), F(1))


def test_local_growth_does_not_imply_global_persistence() -> None:
    assert nonlinear_update(F(1, 8)) == F(1, 4)
    assert nonlinear_update(F(3, 4)) == F(0)
    assert nonlinear_update(nonlinear_update(F(3, 4))) == F(0)
