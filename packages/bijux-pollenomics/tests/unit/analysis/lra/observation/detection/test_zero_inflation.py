from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.detection.zero_inflation import (
    identify_two_trial_law,
    structural_fraction,
)


def test_equal_zero_frequency_has_distinct_mixtures() -> None:
    assert structural_fraction(F(3, 4), F(1, 2)) == F(2, 3)
    assert structural_fraction(F(3, 4), F(1)) == F(3, 4)
    assert identify_two_trial_law((F(3, 4), F(1, 6), F(1, 12))) == (F(2, 3), F(1, 2))
    assert identify_two_trial_law((F(3, 4), F(0), F(1, 4))) == (F(3, 4), F(1))


def test_unidentifiable_and_incompatible_laws() -> None:
    assert identify_two_trial_law((F(1), F(0), F(0))) is None
    with pytest.raises(ValueError):
        structural_fraction(F(1), F(0))
    with pytest.raises(ValueError):
        identify_two_trial_law((F(1, 2), F(1, 2), F(0)))
    with pytest.raises(ValueError):
        structural_fraction(F(1, 10), F(1, 2))
