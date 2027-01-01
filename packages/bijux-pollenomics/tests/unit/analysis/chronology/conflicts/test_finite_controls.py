"""Controls for finite branch and strict depth-order conflicts."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.conflicts.finite_controls import (
    Control,
    minimum_conflict,
    ordered_witness,
)


def test_pairwise_feasible_disconnected_support_has_global_conflict() -> None:
    controls = (
        Control("a", (F(2),)),
        Control("b", (F(1), F(4))),
        Control("c", (F(3),)),
    )
    assert ordered_witness(controls) is None
    result = minimum_conflict(controls)
    assert result is not None
    assert result.controls == ("a", "b", "c")
    assert result.deletion_witnesses == (
        ("a", (F(1), F(3))),
        ("b", (F(2), F(3))),
        ("c", (F(2), F(4))),
    )
    assert (
        ordered_witness(
            (Control("a", (F(2),)), Control("b", (F(5, 2),)), Control("c", (F(3),)))
        )
        is not None
    )


def test_touches_missing_and_resource_refusals_are_distinct() -> None:
    assert minimum_conflict((Control("a", (F(1),)), Control("b", (F(1),)))) is not None
    assert minimum_conflict((Control("a", (F(1),)), Control("b", (F(2),)))) is None
    with pytest.raises(ValueError):
        minimum_conflict((Control("missing", ()),))
    with pytest.raises(ValueError):
        minimum_conflict(tuple(Control(str(i), (F(i),)) for i in range(13)))
    with pytest.raises(ValueError):
        minimum_conflict((Control("a", (F(1),)), Control("a", (F(2),))))


def test_greedy_witness_matches_exhaustive_small_supports() -> None:
    from itertools import combinations, product

    values = (F(0), F(1), F(2))
    supports = tuple(
        group for size in range(1, 4) for group in combinations(values, size)
    )
    for ages in product(supports, repeat=3):
        controls = tuple(Control(str(i), support) for i, support in enumerate(ages))
        brute = tuple(
            candidate
            for candidate in product(*ages)
            if candidate[0] < candidate[1] < candidate[2]
        )
        witness = ordered_witness(controls)
        assert (witness is None) == (not brute)
        if witness is not None:
            assert witness in brute
