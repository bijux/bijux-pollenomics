"""Grouping before correction needs a separately qualified response."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.classification.grouped_response import (
    compare_grouping,
)


def test_equal_response_agrees_and_unequal_response_changes_result() -> None:
    same = compare_grouping(
        (F(1), F(1)),
        (F(2), F(2)),
        other_count=F(2),
        other_response=F(1),
        group_response=F(2),
    )
    assert same.corrected_then_grouped == same.grouped_then_corrected == F(1, 3)
    unequal = compare_grouping(
        (F(1), F(1)),
        (F(1), F(2)),
        other_count=F(2),
        other_response=F(1),
        group_response=F(1),
    )
    assert unequal.corrected_then_grouped == F(3, 7)
    assert unequal.grouped_then_corrected == F(1, 2)


def test_missing_invalid_and_empty_response_are_refused() -> None:
    for responses in ((), (F(0),), (True,)):
        with pytest.raises(ValueError):
            compare_grouping(
                (F(1),),
                responses,
                other_count=F(1),
                other_response=F(1),
                group_response=F(1),
            )  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        compare_grouping(
            (F(0),), (F(1),), other_count=F(0), other_response=F(1), group_response=F(1)
        )
