"""Exact spectral and finite sampling residence-time controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.transport.residence_time import (
    geometric_nyquist,
    minimum_resolvable_amplitude,
    sampled_response,
    two_tap_nyquist,
)


def test_spectral_zero_and_small_nonzero_gain_have_distinct_resolution() -> None:
    assert two_tap_nyquist(F(1, 2)) == 0
    assert minimum_resolvable_amplitude(F(0), F(1, 10)) is None
    transfer = geometric_nyquist(F(9, 10))
    assert transfer == F(1, 19)
    threshold = minimum_resolvable_amplitude(transfer, F(1, 100))
    assert threshold == F(19, 100)
    # At equality noise balls touch; a larger amplitude is required.
    assert threshold * transfer == F(1, 100)
    assert (threshold + F(1, 100)) * transfer > F(1, 100)
    with pytest.raises(ValueError):
        geometric_nyquist(F(1))


def test_short_event_can_be_missed_by_a_specific_slice_design() -> None:
    kernel = (F(1, 2), F(1, 2))
    event = (F(0), F(1), F(0))
    no_event = (F(0), F(0), F(0))
    assert sampled_response(event, kernel, (0,)) == sampled_response(
        no_event, kernel, (0,)
    )
    assert sampled_response(event, kernel, (2,)) == (F(1, 2),)
    with pytest.raises(ValueError):
        sampled_response(event, kernel, (4,))
