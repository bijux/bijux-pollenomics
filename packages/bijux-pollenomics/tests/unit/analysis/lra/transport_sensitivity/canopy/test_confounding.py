"""Feasible witnesses for canopy, wind and vegetation compensation."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.transport_sensitivity.canopy.confounding import (
    CanopyState,
    deposition,
    deposition_bounds,
    fiber,
    wind_response,
)


def test_joint_canopy_fiber_and_independent_anchor() -> None:
    states = (
        CanopyState("no-canopy", Q(1, 4), Q(0)),
        CanopyState("intercepted", Q(1, 2), Q(1, 2)),
    )
    larger = CanopyState("larger", Q(1), Q(1, 4))
    assert deposition_bounds(states + (larger,)) == (
        Q(1, 4),
        Q(3, 4),
        ("no-canopy", "intercepted"),
        ("larger",),
    )
    assert deposition(Q(1, 4), Q(0)) == deposition(Q(1, 2), Q(1, 2)) == Q(1, 4)
    assert fiber(states, Q(1, 4)) == (
        Q(1, 4),
        Q(1, 2),
        ("no-canopy",),
        ("intercepted",),
    )
    assert fiber(states, Q(1, 4), Q(0)) == (
        Q(1, 4),
        Q(1, 4),
        ("no-canopy",),
        ("no-canopy",),
    )
    # On this two-state fiber, alpha*v+beta is constant exactly when alpha=0.
    assert Q(0) * states[0].cover + Q(2) == Q(0) * states[1].cover + Q(2)
    assert states[0].cover != states[1].cover
    assert fiber(states, Q(1)) is None
    assert deposition(Q(1), Q(1)) == 0
    with pytest.raises(ValueError):
        fiber(iter(states), Q(1, 4))  # type: ignore[arg-type]


def test_wind_regimes_overlap_under_physical_cover() -> None:
    assert (
        wind_response((Q(1, 4), Q(1, 4)), "zero")
        == wind_response((Q(1, 2), Q(1, 2)), "pi")
        == (Q(1, 3), Q(1, 3))
    )
    assert wind_response((Q(1, 4), Q(1, 4)), "zero") != wind_response(
        (Q(1, 4), Q(1, 4)), "pi"
    )
    # At theta=pi/2, v=1/2, c=1/3: dv=1/6 cancels dtheta=1 to first order.
    assert Q(1, 6) - Q(1, 2) * Q(1, 3) == 0
    with pytest.raises(ValueError):
        wind_response((Q(1), Q(1)), "pi")
    with pytest.raises(ValueError):
        wind_response((Q(0), Q(0)), "unknown")
