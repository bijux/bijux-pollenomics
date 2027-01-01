"""Conditional charcoal fragment support and deposition ambiguity controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.charcoal_observations import (
    CharcoalHistory,
    compatible_histories,
)


def test_deposition_change_can_mimic_an_emission_peak() -> None:
    pulse = CharcoalHistory(
        "emission peak", "site", ("a", "b"), (F(1), F(2)), (F(1), F(1))
    )
    deposition = CharcoalHistory(
        "deposition change", "site", ("a", "b"), (F(1), F(1)), (F(1), F(2))
    )
    result = compatible_histories(
        (pulse, deposition),
        site="site",
        sample_ids=("a", "b"),
        observations=(F(1), F(2)),
    )
    assert result == ("emission peak", "deposition change")
    assert pulse.fragments == deposition.fragments


def test_unreported_channel_differs_from_observed_zero() -> None:
    zero = CharcoalHistory("zero", "site", ("a",), (F(0),), (F(1),))
    positive = CharcoalHistory("positive", "site", ("a",), (F(1),), (F(1),))
    assert compatible_histories(
        (zero, positive), site="site", sample_ids=("a",), observations=(None,)
    ) == ("zero", "positive")
    assert compatible_histories(
        (zero, positive), site="site", sample_ids=("a",), observations=(F(0),)
    ) == ("zero",)
    with pytest.raises(ValueError, match="aligned"):
        compatible_histories(
            (zero,), site="other", sample_ids=("a",), observations=(F(0),)
        )
    with pytest.raises(ValueError):
        CharcoalHistory("invalid", "site", ("a",), (F(-1),), (F(1),))
