"""Joint chronology admission is not independent marginal conditioning."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.joint_admission import (
    AgePair,
    condition_ordered_ages,
)


def test_order_conditioning_changes_fair_independent_marginal() -> None:
    law = tuple(AgePair(f"{a}{b}", F(a), F(b), F(1, 4)) for a in (0, 1) for b in (0, 1))
    result = condition_ordered_ages(law, younger_event=F(1))
    assert result.admitted_mass == F(3, 4)
    assert result.excluded_mass == F(1, 4)
    assert result.unconditional_event == F(1, 2)
    assert result.conditional_event == F(1, 3)
    assert result.admitted_ids == ("00", "01", "11")
    assert condition_ordered_ages(
        tuple(reversed(law)), younger_event=F(1)
    ).conditional_event == F(1, 3)


def test_zero_admission_and_invalid_laws_are_not_conditioned() -> None:
    rejected = (AgePair("a", F(2), F(1), F(1)),)
    with pytest.raises(ValueError, match="zero probability"):
        condition_ordered_ages(rejected, younger_event=F(2))
    row = AgePair("a", F(0), F(1), F(1, 2))
    with pytest.raises(ValueError, match="unique"):
        condition_ordered_ages((row, row), younger_event=F(0))
    with pytest.raises(ValueError, match="sum exactly"):
        condition_ordered_ages((row,), younger_event=F(0))
    full = condition_ordered_ages((AgePair("a", F(0), F(1), F(1)),), younger_event=F(0))
    assert (
        full.excluded_mass == 0
        and full.conditional_event == full.unconditional_event == 1
    )
