"""Synthetic joint-state witnesses for ancient ancestry contamination."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.genetics.contamination_bounds import (
    Individual,
    State,
    ancestry_contrast_bounds,
    observed_frequency,
)


def state(first: Individual, second: Individual) -> State:
    return State(F(0), F(1), first, second)


def test_distinct_ancestries_produce_identical_observations() -> None:
    clean = Individual(F(1, 5), F(0), F(0))
    contaminated = Individual(F(4, 5), F(3, 4), F(0))
    second = Individual(F(1, 2), F(0), F(0))
    candidates = (state(clean, second), state(contaminated, second))
    assert (
        observed_frequency(candidates[0], clean)
        == observed_frequency(candidates[1], contaminated)
        == F(1, 5)
    )
    result = ancestry_contrast_bounds(
        candidates, ((F(1, 5), F(1, 5)), (F(1, 2), F(1, 2)))
    )
    assert result is not None
    assert (result.minimum, result.maximum) == (F(-3, 10), F(3, 10))
    assert (result.minimum_state, result.maximum_state) == candidates
    assert (
        ancestry_contrast_bounds(candidates, ((F(1, 5), F(1, 5)), (F(0), F(0)))) is None
    )


def test_near_and_complete_contamination() -> None:
    low = Individual(F(0), F(99, 100), F(1, 3))
    high = Individual(F(1), F(99, 100), F(1, 3))
    shared = state(low, high)
    assert observed_frequency(shared, high) - observed_frequency(shared, low) == F(
        1, 100
    )
    at_one = Individual(F(0), F(1), F(1, 3))
    at_one_other = Individual(F(1), F(1), F(1, 3))
    full = state(at_one, at_one_other)
    assert (
        observed_frequency(full, at_one)
        == observed_frequency(full, at_one_other)
        == F(1, 3)
    )


def test_invalid_states_and_empty_roster_are_refused() -> None:
    valid = Individual(F(0), F(0), F(0))
    with pytest.raises(ValueError):
        ancestry_contrast_bounds((), ((F(0), F(1)), (F(0), F(1))))
    with pytest.raises(ValueError):
        observed_frequency(state(valid, valid), Individual(F(1), F(2), F(0)))
    with pytest.raises(ValueError):
        ancestry_contrast_bounds((state(valid, valid),), ((F(1), F(0)), (F(0), F(1))))
