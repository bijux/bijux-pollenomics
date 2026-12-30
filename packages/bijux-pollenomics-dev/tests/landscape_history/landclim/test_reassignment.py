"""Check both coupling witnesses against finite allocations and the paired source."""

from fractions import Fraction as F
from itertools import combinations_with_replacement, permutations
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.reassignment import (
    coupling_bounds,
    replay_southern_pair,
)

ROOT = Path(__file__).resolve().parents[5]


def test_all_small_three_category_margins_match_enumeration() -> None:
    axis = ("a", "b", "c")
    words = list(combinations_with_replacement(axis, 4))
    for older in words:
        for newer in words:
            before = {key: F(older.count(key), 4) for key in axis}
            after = {key: F(newer.count(key), 4) for key in axis}
            result = coupling_bounds(before, after)
            observed = [
                F(sum(x != y for x, y in zip(older, permutation, strict=True)), 4)
                for permutation in set(permutations(newer))
            ]
            assert (result.minimum_change, result.maximum_change) == (
                min(observed),
                max(observed),
            )
            for matrix in (result.least_change, result.most_change):
                assert tuple(map(sum, matrix)) == tuple(before.values())
                assert tuple(map(sum, zip(*matrix, strict=True))) == tuple(
                    after.values()
                )


def test_swapped_or_incomplete_axis_is_refused() -> None:
    before = {"a": F(1, 3), "b": F(2, 3)}
    after = {"b": F(1, 3), "a": F(2, 3)}
    for other in (after, {"a": F(1)}, {"a": F(1), "b": F(1)}):
        with pytest.raises(ValueError, match="partition"):
            coupling_bounds(before, other)


def test_weighted_southern_pair_has_two_witnesses_per_grid() -> None:
    replay = replay_southern_pair(ROOT)
    assert len(replay["cells"]) == 8
    assert replay["older_window"] == (100, 350)
    assert replay["younger_window"] == (0, 100)
    assert float(replay["minimum_changed"]) == pytest.approx(0.18548601, abs=5e-9)
    assert float(replay["maximum_changed"]) == pytest.approx(0.88027840, abs=5e-9)
    assert all(
        len(cell.least_change) == len(cell.most_change) == 5
        for cell in replay["cells"].values()
    )
