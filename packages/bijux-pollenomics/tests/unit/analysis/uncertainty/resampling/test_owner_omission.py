"""Enumerated ordered-word controls for owner omission."""

from fractions import Fraction as Q
from itertools import product

import pytest

from bijux_pollenomics.analysis.uncertainty.resampling.owner_omission import (
    independent_omission,
    uniform_without_replacement,
)


def test_six_distinct_synthetic_owners_against_every_ordered_word() -> None:
    owners = ("a", "b", "c", "d", "e", "f")
    words = tuple(product(owners, repeat=6))
    assert len(words) == 46656
    for owner in owners:
        count = sum(owner not in word for word in words)
        assert count == 15625
        assert Q(count, len(words)) == independent_omission(Q(1, 6), 6)
    assert ("a", "a", "a", "a", "a", "a") in words


def test_nonuniform_and_without_replacement_laws() -> None:
    assert independent_omission(Q(1, 2), 6) == Q(1, 64)
    assert independent_omission(Q(1, 2), 6) != independent_omission(Q(1, 6), 6)
    assert uniform_without_replacement(6, 3) == Q(1, 2)
    assert uniform_without_replacement(6, 6) == 0
    assert independent_omission(Q(1, 6), 0) == uniform_without_replacement(6, 0) == 1
    for invalid in ((0, 0), (6, 7), (6, -1), (True, 1)):
        with pytest.raises(ValueError):
            uniform_without_replacement(*invalid)
    with pytest.raises(ValueError):
        independent_omission(Q(2), 3)
