"""Compare normalized multinomial information with direct probability derivatives."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.information import (
    normalized_information,
)


def test_common_scale_is_null_and_contrast_has_information() -> None:
    d = (F(1), F(1))
    derivatives = ((F(1), F(1)), (F(1), F(-1)))
    actual = normalized_information(d, derivatives, 2)
    assert actual == ((F(0), F(0)), (F(0), F(2)))
    # Independent direct dp formula: dp1/dcontrast=1/2, dp2/dcontrast=-1/2.
    assert actual[1][1] == 2 * (F(1, 2) ** 2 / F(1, 2) + F(-1, 2) ** 2 / F(1, 2))
    assert normalized_information(d, derivatives, 0) == ((F(0), F(0)), (F(0), F(0)))


def test_zero_deposition_and_invalid_counts_are_refused() -> None:
    with pytest.raises(ValueError, match="positive"):
        normalized_information((F(0), F(1)), ((F(1),), (F(1),)), 1)
    with pytest.raises(ValueError, match="nonnegative"):
        normalized_information((F(1),), ((F(1),),), True)
