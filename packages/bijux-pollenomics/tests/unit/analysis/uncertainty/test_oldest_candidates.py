"""Finite controls for independent, sample-owned BP age intervals."""

from itertools import permutations, product

import pytest

from bijux_pollenomics.analysis.uncertainty.oldest_candidates import (
    DatedSample,
    oldest_candidates,
)


def test_maxima_and_winners_match_all_small_integer_completions() -> None:
    intervals = tuple((a, b) for a in range(3) for b in range(a, 3))
    for box in product(intervals, repeat=3):
        rows = tuple(DatedSample(str(i), *interval) for i, interval in enumerate(box))
        outcomes = tuple(product(*(range(a, b + 1) for a, b in box)))
        maxima = {max(outcome) for outcome in outcomes}
        possible = {
            str(i) for x in outcomes for i, age in enumerate(x) if age == max(x)
        }
        unique = {
            str(i)
            for i in range(3)
            if all(x[i] > max(v for j, v in enumerate(x) if i != j) for x in outcomes)
        }
        answer = oldest_candidates(rows)
        assert maxima == set(
            range(answer.maximum_range[0], answer.maximum_range[1] + 1)
        )
        assert set(answer.possible) == possible
        assert ({answer.always_unique} if answer.always_unique else set()) == unique
        assert all(oldest_candidates(order) == answer for order in permutations(rows))


def test_equal_endpoints_allow_ties_and_missing_is_not_zero() -> None:
    rows = (DatedSample("a", 1, 2), DatedSample("b", 2, 3))
    assert oldest_candidates(rows).possible == ("a", "b")
    assert oldest_candidates(rows).always_unique is None
    for invalid in (
        (),
        (DatedSample("a", 0, 1),) * 2,
        (DatedSample("a", None, 1),),
        (DatedSample("a", True, 1),),
    ):
        with pytest.raises(ValueError):
            oldest_candidates(invalid)  # type: ignore[arg-type]
