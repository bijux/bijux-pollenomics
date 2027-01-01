"""Exact dry-mass and age-depth joint-density controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.coordinates.mass_depth import DensityFamily
from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


def test_joint_mass_control_bounds_event_age_and_density_error() -> None:
    family = DensityFamily(Interval(F(1), F(3)), F(4), F(1))
    assert family.first_density == family.event_age == Interval(F(1), F(3))
    assert family.layers(F(1)) == (F(1), F(3))
    assert family.layers(F(3)) == (F(3), F(1))
    assert family.layers(F(2)) == (F(2), F(2))
    assert family.constant_density_error(F(2)) == 1


def test_constant_density_and_incompatible_or_zero_controls() -> None:
    constant = DensityFamily(Interval(F(2), F(2)), F(4), F(3))
    assert constant.event_age == Interval(F(6), F(6))
    assert constant.constant_density_error(F(2)) == 0
    with pytest.raises(ValueError):
        DensityFamily(Interval(F(0), F(2)), F(2), F(1))
    with pytest.raises(ValueError):
        DensityFamily(Interval(F(1), F(2)), F(5), F(1))
    with pytest.raises(ValueError):
        constant.constant_density_error(F(1))
