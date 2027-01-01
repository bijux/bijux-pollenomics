"""Entropy identification under a finite reported taxonomic resolution."""

from fractions import Fraction as F
from math import log

import pytest

from bijux_pollenomics.analysis.lra.vegetation.taxon_resolution.entropy import (
    Group,
    aggregate,
    allocations,
    entropy,
    weighted_mean,
)


def test_attained_extrema_with_group_caps() -> None:
    low, high = allocations((Group(F(1, 2), 3, F(1, 3)), Group(F(1, 2), 1, F(1))))
    assert low == (F(1, 3), F(1, 6), F(0), F(1, 2))
    assert high == (F(1, 6), F(1, 6), F(1, 6), F(1, 2))
    assert entropy(low) < entropy(high)
    # Exhaustive finite grid of admissible allocations, including boundaries.
    for a in range(5):
        for b in range(5):
            c = 6 - a - b
            if 0 <= c <= 4:
                candidate = tuple(F(x, 12) for x in (a, b, c)) + (F(1, 2),)
                assert (
                    entropy(low) - 1e-14 <= entropy(candidate) <= entropy(high) + 1e-14
                )


def test_one_taxon_equal_split_and_zero_share() -> None:
    assert allocations((Group(F(1), 1, F(1)),)) == ((F(1),), (F(1),))
    low, high = allocations((Group(F(1), 2, F(1)), Group(F(0), 2, F(1))))
    assert entropy(low) == 0
    assert entropy(high) == pytest.approx(log(2))


def test_time_resolution_and_common_operator() -> None:
    latent = (F(1, 2), F(1, 2))
    fine = aggregate(latent, ((0,), (1,)))
    coarse = aggregate(latent, ((0, 1),))
    assert entropy(fine) == pytest.approx(log(2))
    assert entropy(coarse) == 0
    assert aggregate(latent, ((0, 1),)) == coarse
    assert aggregate((F(1), F(0)), ((0, 1),)) == coarse
    # Two equally weighted sites: source-specific average differs from a common resolution.
    before = weighted_mean((entropy(fine), entropy(coarse)), (F(1, 2), F(1, 2)))
    after = weighted_mean((entropy(coarse), entropy(coarse)), (F(1, 2), F(1, 2)))
    assert before == pytest.approx(log(2) / 2)
    assert after == 0


@pytest.mark.parametrize(
    "groups",
    [(Group(F(1), 0, F(1)),), (Group(F(1), 2, F(1, 3)),), (Group(F(1, 2), 1, F(1)),)],
)
def test_invalid_group_universe_refused(groups: tuple[Group, ...]) -> None:
    with pytest.raises(ValueError):
        allocations(groups)


def test_overlapping_and_missing_taxa_are_rejected() -> None:
    with pytest.raises(ValueError):
        aggregate((F(1, 2), F(1, 2)), ((0,), (0,)))
    with pytest.raises(ValueError):
        aggregate((F(1, 2), F(1, 2)), ((0,),))


def test_nonfinite_site_entropy_is_refused() -> None:
    with pytest.raises(ValueError):
        weighted_mean((float("nan"),), (F(1),))
    with pytest.raises(ValueError):
        weighted_mean((float("inf"),), (F(1),))
