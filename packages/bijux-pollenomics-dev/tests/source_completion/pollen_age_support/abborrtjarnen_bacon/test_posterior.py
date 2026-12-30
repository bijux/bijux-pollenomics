"""Check source-rate semantics and complete conditional scoring populations."""

from __future__ import annotations

from typing import cast

import numpy as np
from numpy.typing import NDArray
import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.posterior import (
    physical_ages,
    score_draws,
)


def test_innovations_are_transformed_before_age_integration() -> None:
    states = np.asarray([[0, 2, 10, 0.5], [-52, 2, 10, 0.5]], dtype=float)
    actual = physical_ages(states, np.asarray([0, 2.5, 5, 10]), 0, 5)
    np.testing.assert_array_equal(actual, [[0, 15, 30, 80], [-52, -37, -22, 28]])


def test_native_section_support_is_distinct_from_requested_sample_range() -> None:
    states = np.asarray([[0, *([1] * 51), 0.3]], dtype=float)
    actual = physical_ages(states, np.asarray([648, 896, 903]), 648, 5)
    np.testing.assert_array_equal(actual, [[0, 248, 255]])
    with pytest.raises(ValueError, match="beyond the saved model"):
        physical_ages(states, np.asarray([903.1]), 648, 5)


@pytest.mark.parametrize("memory", [0, 1, -0.1, np.nan])
def test_invalid_native_memory_is_refused(memory: float) -> None:
    with pytest.raises(ValueError, match="support|Finite"):
        physical_ages(np.asarray([[0, 2, 10, memory]]), np.asarray([0]), 0, 5)


def test_shared_draws_preserve_empty_bins_and_signed_ages() -> None:
    ages = np.asarray([[0, 500], [499, 499], [-1, 500]], dtype=float)
    counts = np.asarray([[1, 0], [0, 1]], dtype=np.int64)
    predictions = np.asarray([[[1, 0], [0, 1]], [[0, 1], [1, 0]]], dtype=float)
    scores, population, support = score_draws(ages, counts, predictions, (0, 1))
    np.testing.assert_array_equal(scores[0], [0, 1])
    assert np.all(np.isnan(scores[1:]))
    np.testing.assert_array_equal(
        support, [[[1, 1], [1, 1]], [[2, 2], [0, 0]], [[0, 0], [1, 1]]]
    )
    assert population == {
        "requested_draws": 3,
        "complete_four_bin_draws": 1,
        "incomplete_draws": 2,
        "empty_draw_bins": {"0": 1, "1": 1},
        "nonempty_zero_mass_draw_bins": {"0": 0, "1": 0},
        "negative_age_cells": 1,
        "ages_above_50000_bp": 0,
    }


def test_present_zero_mass_is_separate_from_an_empty_bin() -> None:
    scores, population, support = score_draws(
        np.asarray([[0, 500]], dtype=float),
        np.asarray([[0, 0], [0, 1]], dtype=np.int64),
        np.asarray([[[1, 0], [0, 1]]], dtype=float),
        (0, 1),
    )
    assert np.all(np.isnan(scores))
    np.testing.assert_array_equal(support, [[[1, 0], [1, 1]]])
    assert population["empty_draw_bins"] == {"0": 0, "1": 0}
    assert population["nonempty_zero_mass_draw_bins"] == {"0": 1, "1": 0}


def test_fractional_counts_and_nonclosed_predictions_are_refused() -> None:
    ages = np.asarray([[0]], dtype=float)
    with pytest.raises(ValueError, match="nonnegative counts"):
        score_draws(
            ages,
            cast(NDArray[np.int64], np.asarray([[0.5, 0.5]])),
            np.asarray([[[0.5, 0.5]]]),
            (0,),
        )
    with pytest.raises(ValueError, match="not closed"):
        score_draws(
            ages, np.asarray([[1, 1]], dtype=np.int64), np.asarray([[[0.2, 0.2]]]), (0,)
        )


def test_four_bin_order_preserves_exact_ties_and_a_sub_ulp_win() -> None:
    from fractions import Fraction

    from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.posterior import (
        score_draws_with_order,
    )

    observed = np.asarray([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 1, 15, 16])
    left = np.asarray([3, 4, 6, 3, 3, 2, 6, 4, 2, 3, 6, 2, 4, 5, 5, 6]) / 64
    right = left.copy()
    right[[0, 13]] = left[[13, 0]]
    ages = np.asarray([[10, 510, 1010, 1510], [10, 510, 1010, 1010]], dtype=float)
    counts = np.asarray([observed] * 4, dtype=np.int64)
    bins = (0, 1, 2, 3)

    def exact_loss(composition: NDArray[np.float64]) -> Fraction:
        total = int(observed.sum())
        return sum(
            (
                abs(Fraction(int(count), total) - Fraction(float(prediction)))
                for count, prediction in zip(observed, composition, strict=True)
            ),
            start=Fraction(0),
        )

    predictions = np.tile(np.asarray([left, right])[:, None, :], (1, 4, 1))
    scores, population, _, winners = score_draws_with_order(
        ages, counts, predictions, bins
    )
    assert exact_loss(left) == exact_loss(right)
    assert scores[0, 0] != scores[0, 1]
    assert winners.tolist() == [-1, -1]
    assert population["complete_four_bin_draws"] == 1

    # Exchange one binary64 spacing between opposing residuals in the final bin.
    better = right.copy()
    delta = np.spacing(0.09375)
    better[0] -= delta
    better[15] += delta
    assert sum(map(Fraction, better)) == 1
    assert 0 < exact_loss(left) - exact_loss(better) < Fraction(1, 10**15)
    predictions[1, 3] = better
    _, _, _, winners = score_draws_with_order(ages, counts, predictions, bins)
    assert winners.tolist() == [1, -1]
    _, _, _, swapped = score_draws_with_order(ages, counts, predictions[::-1], bins)
    assert swapped.tolist() == [0, -1]
