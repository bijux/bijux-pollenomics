from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.coarse_allocation import (
    group_cover_bounds,
)


def test_unequal_and_equal_fine_responses_have_attained_bounds():
    kwargs = {"fine_taxa": ("a", "b"), "other_taxa": ("other",)}
    assert group_cover_bounds(Q(1, 2), Q(1, 2), Q(1), Q(2), Q(1), **kwargs) == (
        Q(1, 3),
        Q(1, 2),
    )
    assert group_cover_bounds(Q(1, 2), Q(1, 2), Q(1), Q(1), Q(1), **kwargs) == (
        Q(1, 2),
        Q(1, 2),
    )
    assert group_cover_bounds(Q(0), Q(1), Q(1), Q(2), Q(1), **kwargs) == (0, 0)


def test_overlapping_axes_and_impossible_denominator_are_refused():
    with pytest.raises(ValueError):
        group_cover_bounds(
            Q(1, 2),
            Q(1, 2),
            Q(1),
            Q(1),
            Q(1),
            fine_taxa=("parent", "child"),
            other_taxa=("child",),
        )
    with pytest.raises(ValueError):
        group_cover_bounds(
            Q(1, 2), Q(1), Q(1), Q(1), Q(1), fine_taxa=("a", "b"), other_taxa=("other",)
        )
