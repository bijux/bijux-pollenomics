from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.land_cover.local_area import local_bounds


def test_sharp_endpoints_and_full_support():
    assert local_bounds(Q(10), Q(2), Q(3, 10), total_unit="km2", local_unit="km2") == (
        Q(0),
        Q(1),
        Q(3, 8),
        Q(1, 8),
    )
    assert local_bounds(Q(10), Q(10), Q(3, 10), total_unit="km2", local_unit="km2") == (
        Q(3, 10),
        Q(3, 10),
        None,
        None,
    )
    low, high, outside_low, outside_high = local_bounds(
        Q(10), Q(4), Q(9, 10), total_unit="km2", local_unit="km2"
    )
    assert (low, high) == (Q(3, 4), Q(1))
    assert outside_low == 1 and outside_high == Q(5, 6)


def test_zero_area_and_unit_mismatch_refused():
    for local, unit in ((Q(0), "km2"), (Q(2), "m2")):
        with pytest.raises(ValueError):
            local_bounds(Q(10), local, Q(3, 10), total_unit="km2", local_unit=unit)
