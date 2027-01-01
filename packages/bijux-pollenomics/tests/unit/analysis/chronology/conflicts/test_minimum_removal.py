"""Minimum repairs are distinct from minimum conflict subsets."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.conflicts.finite_controls import (
    Control,
    ordered_witness,
)
from bijux_pollenomics.analysis.chronology.conflicts.minimum_removal import (
    minimum_removals,
)


def test_joint_conflict_has_three_tied_one_control_repairs() -> None:
    controls = (
        Control("a", (F(2),)),
        Control("b", (F(1), F(4))),
        Control("c", (F(3),)),
    )
    repairs = minimum_removals(controls)
    assert {r.removed for r in repairs} == {("a",), ("b",), ("c",)}
    for repair in repairs:
        kept = tuple(c for c in controls if c.identity in repair.retained)
        assert ordered_witness(kept) == repair.witness
    assert minimum_removals((controls[0], controls[1]))[0].removed == ()


def test_minimum_cardinality_is_stronger_than_inclusion_minimal() -> None:
    controls = (Control("a", (F(2),)), Control("b", (F(3),)), Control("c", (F(1),)))
    repairs = minimum_removals(controls)
    assert [r.removed for r in repairs] == [("c",)]
    assert ordered_witness((controls[2],)) is not None
    assert ordered_witness((controls[0], controls[2])) is None
    assert ordered_witness((controls[1], controls[2])) is None
    with pytest.raises(ValueError):
        minimum_removals((Control("a", ()),))
