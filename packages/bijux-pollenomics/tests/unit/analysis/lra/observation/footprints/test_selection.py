from fractions import Fraction as Q
from itertools import combinations

import pytest

from bijux_pollenomics.analysis.lra.observation.footprints.selection import (
    greedy_coverage,
    weighted_union,
)


def test_union_greedy_and_exact_diminishing_returns() -> None:
    areas = (Q(1), Q(1), Q(1))
    supports = ((True, True, False), (False, True, True), (True, True, False))
    assert weighted_union(areas, supports, (0, 2)) == 2
    assert greedy_coverage(areas, supports, 2) == (0, 1)
    assert weighted_union(areas, supports, greedy_coverage(areas, supports, 2)) == 3
    all_sets = [tuple(c) for k in range(4) for c in combinations(range(3), k)]
    for a in all_sets:
        for b in all_sets:
            if not set(a) <= set(b):
                continue
            for i in set(range(3)) - set(b):
                gain_a = weighted_union(areas, supports, (*a, i)) - weighted_union(
                    areas, supports, a
                )
                gain_b = weighted_union(areas, supports, (*b, i)) - weighted_union(
                    areas, supports, b
                )
                assert gain_a >= gain_b


def test_zero_budget_and_invalid_weights() -> None:
    assert greedy_coverage((Q(0),), ((True,),), 0) == ()
    with pytest.raises(ValueError):
        greedy_coverage((Q(-1),), ((True,),), 1)
    with pytest.raises(ValueError):
        weighted_union((Q(1),), ((True,),), (0, 0))
