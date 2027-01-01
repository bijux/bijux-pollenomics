from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.region_order import (
    Scenario,
    difference_bounds,
)


def test_shared_additive_component_and_crossing():
    shared = (Scenario("low", Q(1), Q(0)), Scenario("high", Q(2), Q(1)))
    assert difference_bounds(shared)[:2] == (Q(1), Q(1))
    crossing = (Scenario("a", Q(1), Q(0)), Scenario("b", Q(0), Q(1)))
    assert difference_bounds(crossing) == (-Q(1), Q(1), "b", "a")
    assert difference_bounds((Scenario("zero", Q(1), Q(1)),))[:2] == (0, 0)


def test_missing_empty_and_duplicate_support_are_refused():
    for states in ((), (Scenario("a", Q(1), None),), (Scenario("a", Q(1), Q(0)),) * 2):
        with pytest.raises(ValueError):
            difference_bounds(states)
