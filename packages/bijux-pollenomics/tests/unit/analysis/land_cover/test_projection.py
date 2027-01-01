from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.land_cover.projection import project


def test_signed_increase_reverses_after_clipping_and_closure():
    before = project((Q(2, 5), Q(3, 5), Q(0)))
    after = project((Q(1, 2), Q(-1, 2), Q(1)))
    assert after.signed[0] - before.signed[0] == Q(1, 10)
    assert after.clipped == (Q(1, 2), Q(0), Q(1))
    assert after.reclosed[0] - before.reclosed[0] == -Q(1, 15)


def test_closed_positive_control_and_zero_projection_refusal():
    a = project((Q(1, 4), Q(3, 4)))
    b = project((Q(1, 2), Q(1, 2)))
    assert b.reclosed[0] - a.reclosed[0] == b.signed[0] - a.signed[0] == Q(1, 4)
    with pytest.raises(ValueError):
        project((Q(-1), Q(0)))
