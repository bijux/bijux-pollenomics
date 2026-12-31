"""Source-bound pairwise tests and independent small finite populations."""

from fractions import Fraction
from math import comb
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.common_cover.shared_odds import (
    compare_windows,
    replay,
)

ROOT = Path(__file__).resolve().parents[5]


def test_conditioning_eliminates_the_shared_odds_at_every_supported_allocation() -> (
    None
):
    first, second = ((2, 0), (0, 2)), ((0, 2), (2, 0))
    result = compare_windows(first, second)
    assert result.support == (0, 2)
    for odds in (Fraction(1, 3), Fraction(1), Fraction(5)):
        weights = [
            comb(2, k) ** 2 * odds**k * comb(2, 2 - k) ** 2 * odds ** (2 - k)
            for k in range(3)
        ]
        assert result.upper_tail == weights[-1] / sum(weights)
        assert result.p_value == Fraction(1, 9)
    assert compare_windows(second, first).p_value == result.p_value
    assert compare_windows(first[::-1], second[::-1]).p_value == result.p_value
    assert compare_windows(((0, 0), (0, 2)), ((0, 3), (0, 4))).p_value == 1
    with pytest.raises(ValueError, match="measured integer"):
        compare_windows(((True, 2), (0, 2)), second)


def test_retained_shared_odds_family_and_within_site_mask() -> None:
    result = replay(ROOT)
    assert result.cores == ("BOKE", "BUS")
    assert result.threshold == Fraction(1, 1560)
    assert len(result.pairs) == 78
    assert sum(row.rejected for row in result.pairs) == 33
    assert [(a[0], b[0]) for a, b in result.within_site_unflagged_rejections] == [
        (0, 2700),
        (100, 2700),
        (1200, 3200),
        (2700, 3200),
    ]
    assert all(
        len(set(sum(row.sample_ids, ()))) == sum(map(len, row.sample_ids))
        for row in result.pairs
    )
