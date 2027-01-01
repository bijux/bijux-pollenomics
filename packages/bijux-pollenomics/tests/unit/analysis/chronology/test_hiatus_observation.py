"""Distinguish missing support from observed absence in finite histories."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.hiatus_observation import (
    History,
    observed_record,
)


def test_unobserved_gap_has_distinct_compatible_histories() -> None:
    hiatus = History((F(1, 2), F(1, 2), F(1, 2)), (True, False, True))
    absence = History((F(1, 2), F(0), F(1, 2)), (True, True, True))
    sampled = (True, False, True)
    assert (
        observed_record(hiatus, sampled)
        == observed_record(absence, sampled)
        == ((0, F(1, 2)), (2, F(1, 2)))
    )
    assert observed_record(absence, (True, True, True))[1] == (1, F(0))
    with pytest.raises(ValueError, match="nondeposited"):
        observed_record(hiatus, (True, True, True))


def test_misaligned_or_invalid_support_is_refused() -> None:
    with pytest.raises(ValueError):
        observed_record(History((F(0),), (True,)), ())
    with pytest.raises(ValueError):
        observed_record(History((F(2),), (True,)), (True,))
