"""Check zero-inflation hypotheses on the complete finite detection law."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.risk_neighborhood import total_variation
from bijux_pollenomics.analysis.lra.observation.zero_inflation import (
    replicate_detection_law,
    zero_probability,
)


def test_distinct_full_laws_and_exact_equal_prior_testing_error() -> None:
    a = replicate_detection_law(zero_probability(F(0), F(1, 2)), 2)
    b = replicate_detection_law(zero_probability(F(1, 2), F(1, 2)), 2)
    assert a == (F(1, 4), F(1, 2), F(1, 4))
    assert b == (F(9, 16), F(3, 8), F(1, 16))
    tv = total_variation(a, b)
    # The optimal equal-prior error is half the overlap of the complete laws.
    assert (
        (1 - tv) / 2
        == sum(min(x, y) for x, y in zip(a, b, strict=True)) / 2
        == F(11, 32)
    )
    assert zero_probability(F(1), F(1, 2)) == 1


def test_unsupported_intensity_is_refused_and_zero_replicates_carry_no_information() -> (
    None
):
    with pytest.raises(ValueError, match="strictly positive"):
        zero_probability(F(0), F(1))
    assert replicate_detection_law(F(1, 2), 0) == (F(1),)
