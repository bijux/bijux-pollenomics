"""Finite synthetic trade-offs, not evidence of an actual Swedish design."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.design_frontier import (
    Design,
    LossWeight,
    design_frontier,
    weighted_minima,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.pareto import (
    Attribute,
)

AXES = (
    Attribute("timing", "synthetic-time-loss", "lower"),
    Attribute("cover", "synthetic-cover-loss", "lower"),
    Attribute("expansion", "synthetic-area-loss", "lower"),
)


def _weights(first: F, second: F, third: F) -> tuple[LossWeight, ...]:
    return tuple(
        LossWeight(value, axis.unit)
        for value, axis in zip((first, second, third), AXES, strict=True)
    )


def test_nondominated_point_can_be_unsupported_by_positive_weighted_sum() -> None:
    a = Design("a", F(1), (F(0), F(2), F(0)))
    b = Design("b", F(1), (F(11, 10), F(11, 10), F(0)))
    c = Design("c", F(1), (F(2), F(0), F(0)))
    dominated = Design("dominated", F(1), (F(2), F(2), F(0)))
    tie = Design("same-as-a", F(1), a.losses)
    frontier = design_frontier(AXES, (a, b, c, dominated, tie), budget=F(1))
    assert {item.source_id for item in frontier.nondominated} == {
        "a",
        "b",
        "c",
        "same-as-a",
    }
    # For all positive w1,w2, 1.1*(w1+w2) exceeds
    # min(2*w1,2*w2), which is at most w1+w2. Check exact controls too.
    for w1, w2 in product(range(1, 8), repeat=2):
        winners = weighted_minima(frontier, weights=_weights(F(w1), F(w2), F(1)))
        assert "b" not in {item.source_id for item in winners}
        assert "dominated" not in {item.source_id for item in winners}
    assert {
        item.source_id
        for item in weighted_minima(frontier, weights=_weights(F(2), F(1), F(1)))
    } == {"a", "same-as-a"}


def test_budget_and_unspecified_scaling_refuse_false_comparisons() -> None:
    free = Design("free", F(0), (F(3), F(3), F(3)))
    paid = Design("paid", F(1), (F(0), F(0), F(0)))
    region = design_frontier(AXES, (free, paid), budget=F(0))
    assert region.feasible == region.nondominated == (free,)
    assert region.excluded_by_cost == ("paid",)
    with pytest.raises(ValueError, match="positive exact value"):
        weighted_minima(region, weights=_weights(F(1), F(0), F(1)))
    with pytest.raises(ValueError, match="each declared axis"):
        design_frontier(AXES, (Design("missing", F(0), (F(1),)),), budget=F(0))
    with pytest.raises(ValueError, match="no feasible"):
        weighted_minima(
            design_frontier(AXES, (paid,), budget=F(0)),
            weights=_weights(F(1), F(1), F(1)),
        )


def test_mismatched_or_missing_unit_scaling_is_refused() -> None:
    design = Design("a", F(0), (F(0), F(1), F(2)))
    region = design_frontier(AXES, (design,), budget=F(0))
    with pytest.raises(ValueError, match="matching unit scaling"):
        weighted_minima(
            region,
            weights=(LossWeight(F(1), "wrong-unit"), *_weights(F(1), F(1), F(1))[1:]),
        )
    with pytest.raises(ValueError, match="matching unit scaling"):
        weighted_minima(region, weights=())
