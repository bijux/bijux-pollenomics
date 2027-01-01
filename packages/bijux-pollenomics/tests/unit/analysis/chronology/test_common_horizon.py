"""Test conditional common-horizon support without filling age gaps."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.common_horizon import (
    MaterialSupport,
    common_horizon,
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
