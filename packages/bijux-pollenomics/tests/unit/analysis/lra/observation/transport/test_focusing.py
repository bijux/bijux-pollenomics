"""Exact conditional focusing and internal redistribution witnesses."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.transport.focusing import (
    deposition_bounds,
    lake_mass_balance,
    minimum_focusing_deviation,
    synthetic_focusing_svg,
)


def test_positive_focus_bounds_and_unbounded_near_zero() -> None:
    assert deposition_bounds(F(2), F(1, 2), F(2)) == (F(1), F(4))
    assert deposition_bounds(F(2), F(1), F(1)) == (F(2), F(2))
    assert deposition_bounds(F(2), F(0), F(2)) == (F(1), None)
    assert deposition_bounds(F(0), F(0), F(2)) == (F(0), F(0))
    with pytest.raises(ValueError):
        deposition_bounds(F(2), F(0), F(0))


def test_joint_deviation_witness_and_incompatible_observation() -> None:
    states = ((F(1), F(2)), (F(2), F(1)))
    assert minimum_focusing_deviation(F(2), states) == (F(0), (F(2), F(1)))
    assert minimum_focusing_deviation(F(2), (states[0],)) == (F(1), states[0])
    assert minimum_focusing_deviation(F(3), states) is None


def test_local_redistribution_can_differ_despite_mass_conservation() -> None:
    mean, local = lake_mass_balance((F(3), F(1)), (F(-1), F(1)), (F(1, 2), F(1, 2)))
    assert mean == 2 and local == (F(2), F(2))
    assert (local[0] - 3, local[1] - 1) == (F(-1), F(1))
    figure = synthetic_focusing_svg()
    assert "mean 2" in figure
    assert "core 1: D=3, Y=2" in figure and "core 2: D=1, Y=2" in figure
    with pytest.raises(ValueError, match="conserve"):
        lake_mass_balance((F(3), F(1)), (F(-1), F(0)), (F(1, 2), F(1, 2)))


def test_fixed_atmospheric_input_can_change_core_accumulation() -> None:
    states = ((F(1), F(1)), (F(1), F(2)))
    assert minimum_focusing_deviation(F(1), states) == (F(0), states[0])
    assert minimum_focusing_deviation(F(2), states) == (F(1), states[1])
    assert states[0][0] == states[1][0]
