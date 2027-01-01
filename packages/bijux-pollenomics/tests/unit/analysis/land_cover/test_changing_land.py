from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.land_cover.changing_land import decompose


def test_entry_and_denominator_change_without_common_land_change():
    result = decompose(Q(1), Q(0), Q(1), Q(1, 2), Q(1, 2), None, Q(1))
    assert result == (Q(1, 2), Q(3, 4), Q(0), -Q(1, 4), Q(1, 2), Q(0))
    assert result[1] - result[0] == sum(result[2:])


def test_uniform_cover_fixed_mask_and_absent_common_land():
    same = decompose(Q(1), Q(0), Q(1), Q(1, 2), Q(1, 2), None, Q(1, 2))
    assert same[1] == same[0]
    fixed = decompose(Q(2), Q(0), Q(0), Q(1, 4), Q(3, 4), None, None)
    assert fixed[2:] == (Q(1, 2), Q(0), Q(0), Q(0))
    with pytest.raises(ValueError):
        decompose(Q(0), Q(1), Q(1), Q(0), Q(0), Q(0), Q(0))


def test_absent_land_does_not_receive_an_invented_cover():
    with pytest.raises(ValueError):
        decompose(Q(1), Q(0), Q(1), Q(1, 2), Q(1, 2), Q(0), Q(1))
    with pytest.raises(ValueError):
        decompose(Q(1), Q(0), Q(1), Q(1, 2), Q(1, 2), None, None)
