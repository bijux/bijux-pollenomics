from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.counts.threshold_reallocation import (
    minimum_reallocation,
)


def test_tied_and_above_threshold_have_minimal_opposite_witness() -> None:
    tied = minimum_reallocation(5, 5, F(1, 2))
    assert tied is not None
    assert (tied.moved, tied.indicator, tied.other, tied.exceeds_threshold) == (
        1,
        6,
        4,
        True,
    )
    above = minimum_reallocation(9, 1, F(1, 2))
    assert above is not None
    assert (above.moved, above.indicator, above.other, above.exceeds_threshold) == (
        4,
        5,
        5,
        False,
    )
    assert minimum_reallocation(2, 8, F(1)) is None


def test_formula_matches_all_binary_alternatives_for_small_totals() -> None:
    for total in range(1, 12):
        for count in range(total + 1):
            for threshold in (F(0), F(1, 3), F(1, 2), F(1)):
                original = F(count, total) > threshold
                alternatives = [
                    x for x in range(total + 1) if (F(x, total) > threshold) != original
                ]
                result = minimum_reallocation(count, total - count, threshold)
                if not alternatives:
                    assert result is None
                else:
                    assert result is not None
                    assert result.moved == min(abs(x - count) for x in alternatives)
                    assert result.indicator + result.other == total
                    assert (F(result.indicator, total) > threshold) != original


def test_invalid_counts_are_refused() -> None:
    for a, b, t in (
        (0, 0, F(1, 2)),
        (-1, 2, F(1, 2)),
        (F(1, 2), 2, F(1, 2)),
        (1, 2, F(2)),
    ):
        with pytest.raises(ValueError):
            minimum_reallocation(a, b, t)
