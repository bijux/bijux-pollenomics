from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.source_attribution.preservation_thinning import (
    calibrated_production,
    compatible_survival,
    observed_intensity,
)


def test_equal_laws_and_qualified_calibration() -> None:
    assert observed_intensity(Q(2), Q(1, 2)) == observed_intensity(Q(1), Q(1)) == 1
    assert compatible_survival(Q(1), Q(2)) == Q(1, 2)
    assert compatible_survival(Q(1), Q(1, 2)) is None
    assert calibrated_production(Q(1), Q(1, 2)) == 2
    assert calibrated_production(Q(1), Q(1)) == 1


def test_zero_boundaries_and_invalid_calibration() -> None:
    assert compatible_survival(Q(0), Q(0)) == 1
    assert compatible_survival(Q(0), Q(4)) == 0
    assert compatible_survival(Q(1), Q(0)) is None
    assert calibrated_production(Q(0), Q(1, 2)) == 0
    with pytest.raises(ValueError):
        calibrated_production(Q(0), Q(0))
    with pytest.raises(ValueError):
        observed_intensity(Q(1), Q(2))
    with pytest.raises(ValueError):
        compatible_survival(Q(-1), Q(1))
