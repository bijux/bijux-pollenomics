"""Greedy coverage is checked against every feasible finite selection."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.footprints.coverage_selection import (
    select_coverage,
)


def test_greedy_and_exhaustive_coverage_preserve_union() -> None:
    receivers = (
        ("a", (True, True, False)),
        ("b", (False, True, True)),
        ("c", (False, False, True)),
    )
    result = select_coverage((F(2), F(1), F(2)), receivers, 2)
    assert result.greedy_receivers == ("a", "b")
    assert result.greedy_weight == result.optimal_weight == F(5)
    assert result.guaranteed_fraction == F(3, 4)
    assert result.greedy_weight >= result.guaranteed_fraction * result.optimal_weight
    assert select_coverage((F(2), F(1), F(2)), tuple(reversed(receivers)), 2) == result


def test_duplicate_identity_bad_weights_and_budget_are_refused() -> None:
    with pytest.raises(ValueError, match="unique"):
        select_coverage((F(1),), (("a", (True,)), ("a", (False,))), 1)
    with pytest.raises(ValueError, match="nonnegative"):
        select_coverage((F(-1),), (("a", (True,)),), 1)
    with pytest.raises(ValueError, match="budget"):
        select_coverage((F(1),), (("a", (True,)),), True)
    with pytest.raises(ValueError, match="atom support"):
        select_coverage((F(1),), (("a", (1,)),), 1)  # type: ignore[arg-type]
    assert select_coverage((F(0),), (("a", (True,)),), 1).optimal_weight == 0


def test_greedy_can_be_suboptimal_without_violating_bound() -> None:
    weights = (F(1),) * 6
    candidates = (
        ("a", (True, True, True, True, False, False)),
        ("b", (True, True, False, False, True, False)),
        ("c", (False, False, True, True, False, True)),
    )
    result = select_coverage(weights, candidates, 2)
    assert result.greedy_receivers == ("a", "b")
    assert result.greedy_weight == 5
    assert result.optimal_receivers == ("b", "c")
    assert result.optimal_weight == 6
    assert result.greedy_weight >= result.guaranteed_fraction * result.optimal_weight
