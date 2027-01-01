"""Paired signed and reclosed component controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.vegetation.projection.layers import project


def test_reclosure_can_reverse_raw_direction_without_erasing_signed_layer() -> None:
    older = project((F(1), F(99), F(0)))
    newer = project((F(2), F(298), F(-100)))
    assert newer.signed[0] > older.signed[0]
    assert newer.signed[2] == -100 and newer.clipped[2] == 0
    assert newer.reclosed[0] == F(1, 150) < older.reclosed[0] == F(1, 100)
    assert sum(newer.reclosed) == 1


def test_no_reversal_and_zero_total_refusal() -> None:
    older = project((F(1), F(99), F(0)))
    newer = project((F(2), F(98), F(0)))
    assert newer.reclosed[0] > older.reclosed[0]
    with pytest.raises(ValueError, match="zero total"):
        project((F(-1), F(0)))
    with pytest.raises(ValueError):
        project(iter((F(1),)))  # type: ignore[arg-type]
