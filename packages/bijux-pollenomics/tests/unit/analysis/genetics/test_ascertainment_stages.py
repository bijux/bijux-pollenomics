"""Exact joint-stage controls without multiplying dependent probabilities."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.genetics.ascertainment_stages import (
    StageAtom,
    selected_group_fraction,
)


def test_equal_marginal_stage_rates_can_still_create_selection_bias() -> None:
    group_zero = (
        StageAtom(False, True, True, True, F(1, 4)),
        StageAtom(False, False, False, True, F(1, 4)),
    )
    group_one = tuple(
        StageAtom(True, b, d, True, F(1, 8))
        for b, d in product((False, True), repeat=2)
    )
    law = group_zero + group_one
    assert sum(a.mass for a in law if a.group_one) == F(1, 2)
    for group in (False, True):
        assert sum(a.mass for a in law if a.group_one is group and a.burial) == F(1, 4)
        assert sum(a.mass for a in law if a.group_one is group and a.discovery) == F(
            1, 4
        )
    assert selected_group_fraction(law) == F(1, 3)


def test_unknown_and_zero_selection_are_not_historical_absence() -> None:
    with pytest.raises(ValueError, match="unknown ascertainment"):
        selected_group_fraction((StageAtom(True, None, True, True, F(1)),))
    with pytest.raises(ValueError, match="zero probability"):
        selected_group_fraction((StageAtom(True, False, True, True, F(1)),))
    assert selected_group_fraction(
        (
            StageAtom(True, True, True, True, F(1, 2)),
            StageAtom(False, True, True, True, F(1, 2)),
        )
    ) == F(1, 2)
