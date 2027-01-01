from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.donors.border_support import (
    Target,
    compare,
)


def test_fixed_targets_separate_paired_new_and_missing_support():
    rows = (
        Target("a", "SE", Q(1, 5), Q(3, 10)),
        Target("b", "SE", None, Q(1, 2)),
        Target("c", "SE", Q(1, 4), None),
        Target("d", "SE", None, None),
    )
    assert compare(rows) == (
        ("a", "paired", Q(1, 10)),
        ("b", "cross-border-only", None),
        ("c", "domestic-only", None),
        ("d", "unavailable", None),
    )


def test_duplicate_and_non_swedish_targets_are_refused():
    row = Target("a", "SE", None, None)
    with pytest.raises(ValueError):
        compare((row, row))
    with pytest.raises(ValueError):
        compare((Target("a", "NO", Q(1), Q(1)),))
