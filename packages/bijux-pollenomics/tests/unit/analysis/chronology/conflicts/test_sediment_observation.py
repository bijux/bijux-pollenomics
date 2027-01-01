"""A missing deposition interval is not a measured ecological absence."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.conflicts.sediment_observation import (
    SedimentHistory,
    sampled_pollen,
)


def test_hiatus_and_ecological_absence_can_match_sampled_record() -> None:
    hiatus = SedimentHistory((0, 1, 2), (True, False, True), (F(1), F(1), F(1)))
    absence = SedimentHistory((0, 1, 2), (True, True, True), (F(1), F(0), F(1)))
    assert (
        sampled_pollen(hiatus, (0, 2))
        == sampled_pollen(absence, (0, 2))
        == ((0, F(1)), (2, F(1)))
    )
    assert sampled_pollen(hiatus, (1,)) == ()
    assert sampled_pollen(absence, (1,)) == ((1, F(0)),)
    assert hiatus.deposited != absence.deposited


def test_invalid_and_unknown_sample_support_is_refused() -> None:
    history = SedimentHistory((0, 1), (True, True), (F(1), F(1)))
    with pytest.raises(ValueError):
        sampled_pollen(history, (2,))
    with pytest.raises(ValueError):
        sampled_pollen(SedimentHistory((0, 1), (True, False), (F(1), F(-1))), (0,))
