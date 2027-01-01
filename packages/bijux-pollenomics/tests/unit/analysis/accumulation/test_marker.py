"""Marker ratio units and refusal controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.accumulation.marker import MarkerAliquot, grains_per_cm3


def test_diluted_percent_does_not_change_fixed_marker_concentration() -> None:
    sample = MarkerAliquot("core:sample", "cereal", 10, 10, F(100), F(1))
    assert F(sample.pollen_count, 20) == F(1, 2)
    assert F(sample.pollen_count, 100) == F(1, 10)
    assert grains_per_cm3(sample) == F(100)
    assert grains_per_cm3(MarkerAliquot("s", "c", 0, 10, F(100), F(1))) == 0


@pytest.mark.parametrize(
    "sample",
    [
        MarkerAliquot("s", "c", 10, 0, F(100), F(1)),
        MarkerAliquot("s", "c", 10, 10, F(0), F(1)),
        MarkerAliquot("s", "c", 10, 10, F(100), F(0)),
        MarkerAliquot("s", "c", -1, 10, F(100), F(1)),
        MarkerAliquot("", "c", 10, 10, F(100), F(1)),
    ],
)
def test_missing_or_invalid_marker_support_is_refused(sample: MarkerAliquot) -> None:
    with pytest.raises(ValueError):
        grains_per_cm3(sample)
