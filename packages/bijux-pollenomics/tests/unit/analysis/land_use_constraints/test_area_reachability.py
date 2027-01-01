"""Verify exact interval support and attaining paths across time."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval
from bijux_pollenomics.analysis.land_use_constraints.area_reachability import (
    attaining_path,
    reachable_intervals,
)


def test_endpoints_are_jointly_attainable_with_named_rate_bounds() -> None:
    observations = (Interval(F(0), F(0)), Interval(F(0), F(1)), Interval(F(1), F(1)))
    limits = (F(3, 4), F(3, 4))
    ranges = reachable_intervals(observations, limits)
    assert ranges == (
        Interval(F(0), F(0)),
        Interval(F(1, 4), F(3, 4)),
        Interval(F(1), F(1)),
    )
    for value in (F(1, 4), F(3, 4)):
        path = attaining_path(observations, limits, 1, value)
        assert path[1] == value
        assert all(
            o.lower <= x <= o.upper for o, x in zip(observations, path, strict=True)
        )
        assert all(
            abs(path[i + 1] - path[i]) <= limit for i, limit in enumerate(limits)
        )


def test_empty_and_invalid_models_are_refused_or_reported() -> None:
    obs = (Interval(F(0), F(0)), Interval(F(1), F(1)))
    assert reachable_intervals(obs, (F(1, 2),)) is None
    with pytest.raises(ValueError, match="empty"):
        attaining_path(obs, (F(1, 2),), 0, F(0))
    with pytest.raises(ValueError):
        reachable_intervals((Interval(F(-1), F(1)),), ())


def test_singleton_zero_rate_and_interior_witness() -> None:
    singleton = (Interval(F(1, 4), F(3, 4)),)
    assert attaining_path(singleton, (), 0, F(1, 2)) == (F(1, 2),)
    obs = (Interval(F(0), F(1)),) * 4
    limits = (F(0), F(1, 4), F(0))
    path = attaining_path(obs, limits, 2, F(3, 5))
    assert path[0] == path[1] and path[2] == path[3] == F(3, 5)
    assert abs(path[2] - path[1]) <= F(1, 4)
