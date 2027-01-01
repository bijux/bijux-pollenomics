"""Check composite lower bounds against exact finite decision rules."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.decision_limits import (
    minimax_error_lower_bound,
)
from bijux_pollenomics.analysis.lra.observation.experiments import exhaustive_rule_risks


def test_overlap_makes_low_error_impossible_and_separation_is_only_a_bound() -> None:
    shared = (F(1, 2), F(1, 2))
    positive = (shared, (F(1), F(0)))
    negative = ((F(0), F(1)), shared)
    bound, witnesses = minimax_error_lower_bound(positive, negative)
    assert (bound, witnesses) == (F(1, 2), ((0, 1),))
    losses = ((F(0), F(1)), (F(1), F(0)))
    assert (
        min(exhaustive_rule_risks((shared, shared), (F(1, 2), F(1, 2)), losses))
        == bound
    )
    separated = minimax_error_lower_bound(((F(1), F(0)),), ((F(0), F(1)),))
    assert separated == (F(0), ((0, 0),))


def test_missing_or_unsupported_laws_are_refused() -> None:
    with pytest.raises(ValueError):
        minimax_error_lower_bound((), ((F(1),),))
    with pytest.raises(ValueError, match="observation axis"):
        minimax_error_lower_bound(((F(1),),), ((F(1, 2), F(1, 2)),))
