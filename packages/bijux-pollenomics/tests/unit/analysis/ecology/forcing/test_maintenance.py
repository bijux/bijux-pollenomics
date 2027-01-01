"""Check exact controls for forcing duration and maintained periodic states."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.ecology.forcing.maintenance import (
    minimum_forcing,
    periodic_maintenance,
)


def test_duration_optimum_and_unreachable_target() -> None:
    action_sets = ((F(0), F(1)),) * 3
    result = minimum_forcing((F(0),), action_sets, F(1), (F(2), F(2)))
    assert result is not None and result.duration == 2 and result.final == 2
    independently = [
        sum(bool(u) for u in seq)
        for seq in product((F(0), F(1)), repeat=3)
        if sum(seq) == 2
    ]
    assert result.duration == min(independently)
    assert minimum_forcing((F(0),), action_sets, F(1), (F(4), F(4))) is None
    assert minimum_forcing((F(0),), action_sets, F(1), (F(0), F(0))).duration == 0
    with pytest.raises(ValueError, match="search cap"):
        minimum_forcing((F(0),), action_sets, F(1), (F(0), F(1)), max_schedules=1)


def test_stable_periodic_orbit_and_duty_bound() -> None:
    orbit = periodic_maintenance(F(1, 2), F(1), (True, False), F(2, 3))
    assert orbit is not None
    assert orbit.states == (F(2, 3), F(4, 3))
    assert orbit.duty == F(1, 2) and orbit.minimum_duty == F(1, 3)
    assert periodic_maintenance(F(1, 2), F(1), (False,), F(1, 2)) is None
    constant = periodic_maintenance(F(1, 2), F(1), (True,), F(2))
    assert constant is not None and constant.states == (F(2),) and constant.duty == 1
    with pytest.raises(ValueError):
        periodic_maintenance(F(1), F(1), (True,), F(1))
