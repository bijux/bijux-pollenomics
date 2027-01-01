"""Exact joint dated-control examples for sedimentation breakpoints."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.breakpoint_feasibility import (
    DatedControl,
    feasible_breakpoints,
)
from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


def point(value: F) -> Interval:
    return Interval(value, value)


def solve(
    controls: tuple[DatedControl, ...], a: F = F(1), b: F = F(2)
) -> tuple[Interval, ...]:
    return feasible_breakpoints(
        depth_limit=F(3),
        origin_age=F(0),
        upper_slope=a,
        lower_slope=b,
        controls=controls,
    )


def test_sufficient_configuration_and_breakpoint_at_control() -> None:
    controls = (
        DatedControl(F(1), point(F(1))),
        DatedControl(F(2), point(F(2))),
        DatedControl(F(3), point(F(4))),
    )
    assert solve(controls) == (point(F(2)),)


def test_joint_interval_controls_and_infeasible_history() -> None:
    controls = (
        DatedControl(F(1), point(F(1))),
        DatedControl(F(3), Interval(F(4), F(9, 2))),
    )
    assert solve(controls) == (Interval(F(3, 2), F(2)),)
    assert solve((*controls, DatedControl(F(3), point(F(5))))) == ()


def test_shared_observations_can_have_distinct_positive_histories() -> None:
    control = (DatedControl(F(2), point(F(2))),)
    first = feasible_breakpoints(
        depth_limit=F(2),
        origin_age=F(0),
        upper_slope=F(1, 2),
        lower_slope=F(3, 2),
        controls=control,
    )
    second = feasible_breakpoints(
        depth_limit=F(2),
        origin_age=F(0),
        upper_slope=F(3, 4),
        lower_slope=F(7, 4),
        controls=control,
    )
    assert first == (point(F(1)),)
    assert second == (point(F(3, 2)),)


def test_equal_slopes_and_invalid_inputs() -> None:
    assert solve((DatedControl(F(1), point(F(1))),), F(1), F(1)) == (
        Interval(F(0), F(3)),
    )
    for slope in (F(0), F(-1)):
        with pytest.raises(ValueError, match="Positive rational"):
            solve((), slope)
    with pytest.raises(ValueError, match="within the depth domain"):
        solve((DatedControl(F(4), point(F(4))),))
