"""Evidence-order controls use exact values and explicitly synthetic sites."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.pareto import (
    Attribute,
    Candidate,
    compare,
    comparisons,
    utility,
)

AXES = (Attribute("chronology", "score", "higher"), Attribute("travel", "km", "lower"))


def test_dominance_tie_tradeoff_and_unknown_are_distinct() -> None:
    better = Candidate("synthetic-a", (F(2), F(1)))
    worse = Candidate("synthetic-b", (F(1), F(2)))
    tied = Candidate("synthetic-c", (F(2), F(1)))
    tradeoff = Candidate("synthetic-d", (F(3), F(3)))
    missing = Candidate("synthetic-e", (None, F(2)))
    assert compare(AXES, better, worse) == "dominates"
    assert compare(AXES, worse, better) == "dominated"
    assert compare(AXES, better, tied) == "tied"
    assert compare(AXES, better, tradeoff) == "incomparable"
    assert compare(AXES, better, missing) == "unknown"
    assert compare(AXES, missing, missing) == "unknown"
    with pytest.raises(ValueError, match="missing evidence"):
        utility(AXES, missing, (F(1), F(1)))


def test_positive_utility_scenarios_reverse_incomparable_candidates() -> None:
    axes = (Attribute("a", "score", "higher"), Attribute("b", "score", "higher"))
    left = Candidate("synthetic-left", (F(1), F(0)))
    right = Candidate("synthetic-right", (F(0), F(1)))
    assert compare(axes, left, right) == "incomparable"
    assert utility(axes, left, (F(2), F(1))) > utility(axes, right, (F(2), F(1)))
    assert utility(axes, left, (F(1), F(2))) < utility(axes, right, (F(1), F(2)))
    assert utility(axes, left, (F(1), F(1))) == utility(axes, right, (F(1), F(1)))


def test_independent_finite_certificate_of_strict_monotone_order() -> None:
    """A coordinatewise larger vector has greater positive linear utility."""
    axes = (Attribute("a", "units-a", "higher"), Attribute("b", "units-b", "higher"))
    vectors = tuple(product(range(3), repeat=2))
    for a, b in product(vectors, repeat=2):
        left = Candidate("left", tuple(map(F, a)))
        right = Candidate("right", tuple(map(F, b)))
        expected = all(x >= y for x, y in zip(a, b, strict=True)) and a != b
        assert (compare(axes, left, right) == "dominates") is expected
        if expected:
            for weights in product((F(1, 2), F(1), F(2)), repeat=2):
                independent_delta = sum(
                    w * (x - y) for w, x, y in zip(weights, a, b, strict=True)
                )
                assert independent_delta > 0
                assert (
                    utility(axes, left, weights) - utility(axes, right, weights)
                    == independent_delta
                )


def test_invalid_axes_values_weights_and_duplicate_owners_refuse() -> None:
    valid = Candidate("one", (F(1), F(1)))
    with pytest.raises(ValueError, match="source identities"):
        comparisons(AXES, (valid, valid))
    with pytest.raises(ValueError, match="attribute roster"):
        compare((AXES[0], AXES[0]), valid, valid)
    with pytest.raises(ValueError, match="attribute roster"):
        compare(AXES, valid, Candidate("short", (F(1),)))
    with pytest.raises(ValueError, match="strictly positive"):
        utility(AXES, valid, (F(0), F(1)))
    with pytest.raises(ValueError, match="exact fractions"):
        Candidate("float-not-exact", (0.1, None))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="direction"):
        Attribute("bad", "score", "ordinal")  # type: ignore[arg-type]
