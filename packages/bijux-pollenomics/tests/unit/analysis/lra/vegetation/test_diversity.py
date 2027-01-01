from fractions import Fraction as Q
from math import log

import pytest

from bijux_pollenomics.analysis.lra.vegetation.diversity import (
    comparison_svg,
    normalized_response,
    shannon,
)


def test_equal_pollen_and_unequal_vegetation_diversity():
    a = (Q(1, 2), Q(1, 2))
    b = (Q(1, 4), Q(3, 4))
    p = (Q(1, 2), Q(1, 2))
    assert normalized_response(a, (Q(1), Q(1))) == p
    assert normalized_response(b, (Q(3), Q(1))) == p
    assert shannon(a) == pytest.approx(log(2))
    assert shannon(b) == pytest.approx(log(4) - 3 * log(3) / 4)
    assert shannon(b) < shannon(a)
    assert normalized_response((Q(0), Q(1)), (Q(2), Q(1))) == (Q(0), Q(1))
    assert shannon((Q(0), Q(1))) == 0
    assert "<rect" in comparison_svg()


def test_invalid_cover_or_zero_productivity_refused():
    with pytest.raises(ValueError):
        normalized_response((Q(1), Q(0)), (Q(0), Q(1)))
    with pytest.raises(ValueError):
        shannon((Q(1), Q(1)))


def test_tiny_positive_composition_does_not_raise_from_float_underflow():
    tiny = Q(1, 10**400)
    assert shannon((tiny, 1 - tiny)) >= 0
