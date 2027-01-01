"""Exact finite controls for marker mixture identifiability."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.marker_reworking import (
    MarkerMixture,
    separation,
)


def test_overlapping_component_laws_do_not_identify_mixture_fraction() -> None:
    in_situ = MarkerMixture(F(0), F(1), ("young", "old"), F(1, 2), F(1, 2), F(0))
    reworked = MarkerMixture(F(0), F(1), ("young", "old"), F(1, 2), F(1, 2), F(1))
    assert (
        in_situ.sample_law(2) == reworked.sample_law(2) == (F(1, 4), F(1, 2), F(1, 4))
    )
    assert separation(in_situ, reworked, count=2) == 0


def test_anchored_components_yield_a_nonzero_separation_and_valid_error_bound() -> None:
    null = MarkerMixture(F(0), F(1), ("young", "old"), F(0), F(1), F(0))
    alternative = MarkerMixture(F(0), F(1), ("young", "old"), F(0), F(1), F(1, 2))
    assert null.sample_law(2) == (F(1), F(0), F(0))
    assert alternative.sample_law(2) == (F(1, 4), F(1, 2), F(1, 4))
    tv = separation(null, alternative, count=2)
    assert tv == F(3, 4)
    assert (1 - tv) / 2 == F(1, 8)
    different_depth = MarkerMixture(F(1), F(2), ("young", "old"), F(0), F(1), F(0))
    with pytest.raises(ValueError, match="axes"):
        separation(null, different_depth, count=2)
    with pytest.raises(ValueError, match="marker count"):
        null.sample_law(0)
