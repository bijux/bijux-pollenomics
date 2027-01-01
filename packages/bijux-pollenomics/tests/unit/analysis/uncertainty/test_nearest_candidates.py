"""Nearest-distance bounds preserve ties and source identity."""

from fractions import Fraction as F
from itertools import permutations, product

import pytest

from bijux_pollenomics.analysis.uncertainty.nearest_candidates import (
    DistanceBound,
    nearest_candidates,
)


def test_exact_ties_are_order_invariant_and_separation_can_be_unique() -> None:
    tied = tuple(DistanceBound(name, F(0), F(0)) for name in ("HOLK", "KALV", "TRAL"))
    for order in permutations(tied):
        answer = nearest_candidates(order)
        assert answer.possible == ("HOLK", "KALV", "TRAL")
        assert answer.always_unique is None
    separated = (DistanceBound("a", F(0), F(1)), DistanceBound("b", F(2), F(3)))
    assert nearest_candidates(separated).always_unique == "a"
    touching = (DistanceBound("a", F(0), F(1)), DistanceBound("b", F(1), F(2)))
    assert nearest_candidates(touching).possible == ("a", "b")
    assert nearest_candidates(touching).always_unique is None


def test_exact_candidate_rule_matches_independent_integer_completions() -> None:
    intervals = tuple((lo, hi) for lo in range(3) for hi in range(lo, 3))
    for box in product(intervals, repeat=3):
        bounds = tuple(
            DistanceBound(str(i), F(lo), F(hi)) for i, (lo, hi) in enumerate(box)
        )
        completions = tuple(product(*(range(lo, hi + 1) for lo, hi in box)))
        possible = {
            str(i)
            for values in completions
            for i, value in enumerate(values)
            if value == min(values)
        }
        always = {
            str(i)
            for i in range(3)
            if all(
                values[i] < min(v for j, v in enumerate(values) if j != i)
                for values in completions
            )
        }
        result = nearest_candidates(bounds)
        assert set(result.possible) == possible
        assert ({result.always_unique} if result.always_unique else set()) == always


def test_missing_duplicate_and_invalid_bounds_are_refused() -> None:
    with pytest.raises(ValueError):
        nearest_candidates(())
    with pytest.raises(ValueError, match="distinct"):
        nearest_candidates((DistanceBound("a", F(0), F(0)),) * 2)
    for lower, upper in ((F(-1), F(0)), (F(2), F(1)), (True, F(1))):
        with pytest.raises(ValueError):
            nearest_candidates((DistanceBound("a", lower, upper),))  # type: ignore[arg-type]
