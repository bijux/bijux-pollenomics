from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.chronology.basin.interval_candidates import (
    Basin,
    candidates,
    distance_bounds,
)


def test_nearest_point_hides_ambiguous_full_uncertainty():
    a = Basin("a", Q(0), Q(1, 2))
    b = Basin("b", Q(3, 2), Q(2))
    assert distance_bounds((Q(0), Q(2)), a) == (Q(0), Q(3, 2))
    assert distance_bounds((Q(0), Q(2)), b) == (Q(0), Q(3, 2))
    assert distance_bounds((Q(1, 4), Q(1, 4)), a) == (Q(0), Q(0))
    assert distance_bounds((Q(1, 4), Q(1, 4)), b) == (Q(5, 4), Q(5, 4))
    assert candidates((Q(0), Q(2)), (a, b), exhaustive=True) == (
        "ambiguous",
        ("a", "b"),
    )
    assert candidates((Q(0), Q(1, 2)), (a, b), exhaustive=False) == (
        "unresolved",
        ("a",),
    )
    assert candidates((Q(0), Q(1, 2)), (a, b), exhaustive=True) == (
        "unique-in-frame",
        ("a",),
    )


def test_invalid_and_empty_candidates_are_not_historical_absence():
    basin = Basin("a", Q(0), Q(1))
    assert candidates((Q(2), Q(3)), (basin,), exhaustive=True) == (
        "no-match-in-frame",
        (),
    )
    with pytest.raises(ValueError):
        candidates((Q(0), Q(1)), (), exhaustive=True)
    with pytest.raises(ValueError):
        candidates((Q(0), Q(1)), iter((basin,)), exhaustive=True)
    with pytest.raises(ValueError):
        distance_bounds((Q(2), Q(1)), basin)
