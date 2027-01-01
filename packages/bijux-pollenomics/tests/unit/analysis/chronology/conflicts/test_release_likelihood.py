"""Release ratios require a common support and unchanged model remainder."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.chronology.conflicts.release_likelihood import (
    Scenario,
    release_odds_sensitivity,
)


def test_equal_release_and_preference_reversal() -> None:
    equal = (
        Scenario("a", True, F(1), F(2), F(2)),
        Scenario("b", False, F(1), F(1), F(1)),
    )
    assert release_odds_sensitivity(equal).multiplier == 1
    changed = (
        Scenario("a", True, F(1), F(2), F(1)),
        Scenario("b", False, F(1), F(1), F(2)),
    )
    result = release_odds_sensitivity(changed)
    assert (result.multiplier, result.lower, result.upper) == (
        F(1, 4),
        F(1, 4),
        F(1, 4),
    )


def test_ratio_enclosure_covers_weighted_joint_scenarios() -> None:
    for weights in product((F(1), F(2), F(3)), repeat=4):
        rows = tuple(
            Scenario(str(i), i < 2, weights[i], F(1), F(i + 1)) for i in range(4)
        )
        result = release_odds_sensitivity(rows)
        assert F(1, 4) == result.lower <= result.multiplier <= result.upper == F(2, 3)


def test_changed_support_and_missing_event_are_refused() -> None:
    a = Scenario("a", True, F(1), F(1), F(1))
    with pytest.raises(ValueError):
        release_odds_sensitivity((a, Scenario("b", False, F(1), F(0), F(1))))
    with pytest.raises(ValueError):
        release_odds_sensitivity((a,))
