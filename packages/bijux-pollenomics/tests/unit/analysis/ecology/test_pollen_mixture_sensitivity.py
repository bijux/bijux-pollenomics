"""Exact synthetic joint mixtures with distinct source-age interpretations."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.pollen_mixture_sensitivity import (
    Mixture,
    mixture_bounds,
)


def test_older_cereal_can_explain_observation_without_contemporary_cereal() -> None:
    scenarios = (
        Mixture(F(1000), F(2000), F(1, 2), F(0), F(1, 2)),
        Mixture(F(1000), F(2000), F(0), F(1, 4), F(1, 2)),
    )
    result = mixture_bounds(
        F(1, 4), scenarios, source="older_redeposition", max_fraction=F(1)
    )
    assert result is not None
    assert (result.lower, result.upper, result.lower_witness, result.upper_witness) == (
        F(0),
        F(1, 4),
        0,
        1,
    )
    constrained = mixture_bounds(
        F(1, 4), scenarios, source="older_redeposition", max_fraction=F(0)
    )
    assert constrained is not None and (constrained.lower, constrained.upper) == (
        F(1, 4),
        F(1, 4),
    )
    assert (
        mixture_bounds(
            F(3, 4), scenarios, source="older_redeposition", max_fraction=F(1)
        )
        is None
    )


def test_modern_intrusion_extremes_and_source_age_validation() -> None:
    scenarios = (
        Mixture(F(1000), F(0), F(1), F(0), F(1, 4)),
        Mixture(F(1000), F(0), F(1), F(1), F(1, 4)),
        Mixture(F(1000), F(0), F(0), F(1, 4), F(1, 4)),
    )
    result = mixture_bounds(
        F(1, 4), scenarios, source="modern_intrusion", max_fraction=F(1)
    )
    assert result is not None and (result.lower, result.upper) == (F(0), F(1))
    zero = mixture_bounds(
        F(1, 4), scenarios, source="modern_intrusion", max_fraction=F(0)
    )
    assert zero is not None and (zero.lower, zero.upper) == (F(1, 4), F(1, 4))
    assert (
        mixture_bounds(F(3, 4), scenarios, source="modern_intrusion", max_fraction=F(1))
        is None
    )
    with pytest.raises(ValueError, match="chronology"):
        mixture_bounds(
            F(1, 4), scenarios, source="older_redeposition", max_fraction=F(1)
        )
