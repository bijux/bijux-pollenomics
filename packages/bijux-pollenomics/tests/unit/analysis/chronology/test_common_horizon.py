"""Test conditional common-horizon support without filling age gaps."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.common_horizon import (
    MaterialSupport,
    common_horizon,
    common_horizon_with_shared_offset,
)
from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


def interval(lower: int, upper: int) -> Interval:
    return Interval(F(lower), F(upper))


def test_multimodal_support_is_not_replaced_by_hull() -> None:
    first = MaterialSupport((interval(1, 2), interval(5, 6)), interval(0, 0))
    second = MaterialSupport((interval(2, 5),), interval(0, 0))
    assert common_horizon((first, second)) == (interval(2, 2), interval(5, 5))
    gap = MaterialSupport((interval(3, 4),), interval(0, 0))
    assert common_horizon((first, gap)) == ()


def test_offset_direction_and_qualified_independent_intervals() -> None:
    terrestrial = MaterialSupport((interval(10, 12),), interval(0, 0))
    aquatic = MaterialSupport((interval(14, 16),), interval(3, 4))
    assert common_horizon((terrestrial, aquatic)) == (interval(10, 12),)
    assert common_horizon((aquatic, terrestrial)) == (interval(10, 12),)


def test_missing_support_is_refused_and_touching_endpoints_retained() -> None:
    with pytest.raises(ValueError):
        common_horizon(())
    with pytest.raises(ValueError):
        common_horizon((MaterialSupport((), interval(0, 0)),))
    a = MaterialSupport((interval(1, 2),), interval(0, 0))
    b = MaterialSupport((interval(2, 3),), interval(0, 0))
    assert common_horizon((a, b)) == (interval(2, 2),)


def test_shared_offset_cannot_be_chosen_independently_for_each_material() -> None:
    offset = interval(0, 2)
    one = (interval(10, 10),)
    two = (interval(12, 12),)
    assert common_horizon(
        (MaterialSupport(one, offset), MaterialSupport(two, offset))
    ) == (interval(10, 10),)
    assert common_horizon_with_shared_offset((one, two), offset) == ()


def test_shared_offset_retains_disconnected_intersections_and_refuses_missing() -> None:
    one = (interval(10, 11), interval(20, 21))
    two = (interval(11, 12), interval(21, 22))
    offset = interval(0, 0)
    assert common_horizon_with_shared_offset((one, two), offset) == (
        interval(11, 11),
        interval(21, 21),
    )
    assert common_horizon_with_shared_offset((two, one), interval(0, 1)) == (
        interval(10, 11),
        interval(20, 21),
    )
    with pytest.raises(ValueError):
        common_horizon_with_shared_offset((one, ()), offset)
