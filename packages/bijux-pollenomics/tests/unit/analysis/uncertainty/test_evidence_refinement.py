from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.evidence_refinement import (
    State,
    bounds_after_refinement,
)


def test_refinement_narrows_the_same_claim_and_redundant_site_does_not():
    states = (State("a", Q(-1)), State("b", Q(1)), State("c", Q(2)))
    assert bounds_after_refinement(states, ("b", "c"), estimand="cover-change") == (
        (Q(-1), Q(2)),
        (Q(1), Q(2)),
    )
    assert bounds_after_refinement(
        states, ("a", "b", "c"), estimand="cover-change"
    ) == ((Q(-1), Q(2)), (Q(-1), Q(2)))


def test_conflict_or_changed_support_is_refused():
    states = (State("a", Q(1)),)
    for retained in ((), ("b",), ("a", "a")):
        with pytest.raises(ValueError):
            bounds_after_refinement(states, retained, estimand="cover-change")
