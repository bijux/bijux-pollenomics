"""Independent finite controls for a synthetic two-contrast design model."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.calibration_design import (
    CalibrationOption,
    compare_designs,
)


def test_distinct_objectives_and_singular_target_are_not_conflated() -> None:
    choices = (
        CalibrationOption("synthetic-a", F(1), (F(4), F(0)), 2),
        CalibrationOption("synthetic-b", F(1), (F(0), F(1)), 2),
    )
    result = compare_designs(choices, budget=F(2))
    assert [row.counts for row in result.maximin] == [(1, 1)]
    assert result.maximin[0].weakest_information == 1
    assert [row.counts for row in result.first_contrast] == [(2, 0)]
    assert result.first_contrast[0].first_contrast_variance == F(1, 8)
    assert result.first_contrast[0].weakest_information == 0
    zero = next(row for row in result.feasible if row.counts == (0, 0))
    assert zero.first_contrast_variance is None
    # Independently enumerate the declared finite population and objective.
    expected = {(a, b) for a, b in product(range(3), repeat=2) if a + b <= 2}
    assert {row.counts for row in result.feasible} == expected
    assert max(min(4 * a, b) for a, b in expected) == 1
    assert max(4 * a for a, _ in expected) == 8


def test_equivalent_designs_are_all_retained_and_empty_budget_is_unresolved() -> None:
    options = (
        CalibrationOption("a", F(1), (F(1), F(1)), 1),
        CalibrationOption("b", F(1), (F(1), F(1)), 1),
    )
    result = compare_designs(options, budget=F(1))
    assert {row.counts for row in result.maximin} == {(0, 1), (1, 0)}
    assert {row.counts for row in result.first_contrast} == {(0, 1), (1, 0)}
    empty = compare_designs(options, budget=F(0))
    assert empty.maximin[0].weakest_information == 0
    assert not empty.first_contrast


def test_invalid_or_unbounded_inputs_refuse_before_enumeration() -> None:
    option = CalibrationOption("a", F(1), (F(1), F(1)), 1)
    with pytest.raises(ValueError, match="unique"):
        compare_designs((option, option), budget=F(1))
    with pytest.raises(ValueError, match="budget"):
        compare_designs((option,), budget=F(-1))
    with pytest.raises(ValueError, match="information"):
        CalibrationOption("a", F(1), (F(-1), F(1)), 1)
    with pytest.raises(ValueError, match="enumeration limit"):
        compare_designs(
            (CalibrationOption("large", F(1), (F(1), F(1)), 100_000),), budget=F(1)
        )


def test_minimum_cost_precision_has_exhaustive_witnesses() -> None:
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.calibration_design import (
        minimum_cost_for_first_contrast,
    )

    options = (
        CalibrationOption("a", F(1), (F(4), F(0)), 2),
        CalibrationOption("b", F(1), (F(0), F(1)), 2),
    )
    witnesses = minimum_cost_for_first_contrast(
        options, budget=F(2), maximum_variance=F(1, 4)
    )
    assert [(w.counts, w.cost, w.first_contrast_variance) for w in witnesses] == [
        ((1, 0), F(1), F(1, 4))
    ]
    assert not minimum_cost_for_first_contrast(
        options, budget=F(1), maximum_variance=F(1, 8)
    )
    assert not minimum_cost_for_first_contrast(
        options[1:], budget=F(2), maximum_variance=F(1)
    )
    with pytest.raises(ValueError, match="maximum variance"):
        minimum_cost_for_first_contrast(options, budget=F(2), maximum_variance=F(0))


def test_minimum_cost_preserves_all_tied_allocations() -> None:
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.calibration_design import (
        minimum_cost_for_first_contrast,
    )

    options = (
        CalibrationOption("a", F(1), (F(2), F(1)), 1),
        CalibrationOption("b", F(1), (F(2), F(1)), 1),
    )
    winners = minimum_cost_for_first_contrast(
        options, budget=F(1), maximum_variance=F(1, 2)
    )
    assert {w.counts for w in winners} == {(1, 0), (0, 1)}
