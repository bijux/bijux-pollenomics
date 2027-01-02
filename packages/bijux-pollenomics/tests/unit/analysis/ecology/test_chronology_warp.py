"""Controls for finite clock invariance and coupled age-depth rates."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.chronology_warp import (
    bp_rate_bounds,
    calendar_rate_bounds,
    map_time,
    transformed_ramp_integral,
    validate_warp,
)


def test_depth_readings_and_anchored_event_shift() -> None:
    identity = ((F(0), F(0)), (F(2), F(2)))
    warp = ((F(0), F(0)), (F(1, 2), F(3, 4)), (F(1), F(1)), (F(2), F(2)))
    for depth in (F(0), F(1, 2), F(1), F(2)):
        assert map_time(warp, map_time(warp, depth), inverse=True) / 2 == depth / 2
    assert map_time(warp, F(1)) == F(1)  # Dated midpoint remains fixed.
    assert map_time(warp, F(1, 2)) == F(3, 4)
    assert transformed_ramp_integral(identity) == F(1)
    assert transformed_ramp_integral(warp) == F(15, 16)
    assert map_time(warp, F(1)) - map_time(warp, F(1, 2)) == F(1, 4)


def test_forbidden_anchor_rate_and_unshared_core_order() -> None:
    warp = ((F(0), F(0)), (F(1), F(3, 2)), (F(2), F(2)))
    assert map_time(warp, F(1)) != F(1)  # Violates a fixed midpoint date.
    assert (F(3, 2) - F(0)) / (F(1) - F(0)) > F(1)  # Violates slope bound 1.
    # Two independently warped cores swap which event is older.
    earlier = ((F(0), F(0)), (F(1, 2), F(1, 4)), (F(2), F(2)))
    later = ((F(0), F(0)), (F(1, 2), F(3, 4)), (F(2), F(2)))
    first_assignment = (map_time(earlier, F(1, 2)), map_time(later, F(1, 2)))
    reversed_assignment = (map_time(later, F(1, 2)), map_time(earlier, F(1, 2)))
    assert first_assignment[0] < first_assignment[1]
    assert reversed_assignment[0] > reversed_assignment[1]
    pairs = ((F(1, 2), F(1, 2)), (F(1), F(2)))
    assert bp_rate_bounds(pairs) == (F(1, 2), F(1))
    assert calendar_rate_bounds(pairs) == (F(-1), F(-1, 2))


def test_refuses_unqualified_clocks_and_zero_age_derivative() -> None:
    for points in ((), ((F(0), F(0)), (F(1), F(0))), ((F(0), F(1)), (F(2), F(2)))):
        with pytest.raises(ValueError):
            validate_warp(points)
    with pytest.raises(ValueError):
        calendar_rate_bounds(((F(1), F(0)),))
    with pytest.raises(ValueError):
        map_time(((F(0), F(0)), (F(2), F(2))), F(3))


def test_coupled_cover_clock_and_endpoint_integrals() -> None:
    from bijux_pollenomics.analysis.ecology.chronology_warp import (
        coupled_integral_bounds,
    )

    identity = ((F(0), F(0)), (F(2), F(2)))
    warp = ((F(0), F(0)), (F(1, 2), F(3, 4)), (F(1), F(1)), (F(2), F(2)))
    scenarios = ((identity, F(1, 2), F(1)), (warp, F(1, 4), F(2)))
    assert coupled_integral_bounds(scenarios) == (F(1, 4), F(15, 32), 0, 1)
    # Cross-combining fields and endpoints would admit unsupported bounds.
    assert coupled_integral_bounds(((identity, F(1, 4), F(1)),))[0] == F(1, 8)
    assert coupled_integral_bounds(((warp, F(1, 2), F(2)),))[1] == F(15, 16)
    assert coupled_integral_bounds(((identity, F(1, 2), F(1, 2)),))[0] == F(1, 16)
    for invalid in ((), ((identity, F(1), F(2)),), ((identity, F(1), F(3)),)):
        with pytest.raises(ValueError):
            coupled_integral_bounds(invalid)


def test_independent_integral_checker_accepts_reversed_depth_orientation() -> None:
    from bijux_pollenomics.analysis.ecology.chronology_warp import (
        coupled_integral_bounds,
    )
    from bijux_pollenomics.analysis.ecology.oriented_integral_verification import (
        oriented_cover_integral,
    )

    identity = ((F(0), F(0)), (F(2), F(2)))
    warp = ((F(0), F(0)), (F(1, 2), F(3, 4)), (F(1), F(1)), (F(2), F(2)))
    result = coupled_integral_bounds(((identity, F(1, 2), F(1)), (warp, F(1, 4), F(2))))
    # u = 2-z reverses the depth axis; traversal and BP age still advance together.
    first = ((F(2), F(0), F(0)), (F(1), F(1), F(1, 2)))
    second = (
        (F(2), F(0), F(0)),
        (F(3, 2), F(3, 4), F(1, 8)),
        (F(1), F(1), F(1, 4)),
        (F(0), F(2), F(1, 2)),
    )
    assert (oriented_cover_integral(first), oriented_cover_integral(second)) == result[
        :2
    ]
    # A reversed sequence changes the integration direction and is not silently accepted.
    with pytest.raises(ValueError, match="orientation"):
        oriented_cover_integral(tuple(reversed(second)))
    with pytest.raises(ValueError, match="orientation"):
        oriented_cover_integral((second[0], second[1], second[0]))
    with pytest.raises(ValueError, match="orientation"):
        oriented_cover_integral(((F(0), F(0), F(0)), (F(1), F(0), F(1))))
