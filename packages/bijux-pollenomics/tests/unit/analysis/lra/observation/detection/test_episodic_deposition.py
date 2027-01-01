"""Complete finite laws and globally enumerated temporal slice designs."""

from fractions import Fraction as F
from typing import cast

import pytest

from bijux_pollenomics.analysis.lra.observation.detection.episodic_deposition import (
    Scenario,
    observed_law,
    optimal_slices,
    total_variation,
)


def test_equal_mean_is_not_equal_observation_law() -> None:
    continuous = (Scenario(F(1), (F(1),)),)
    burst = (Scenario(F(1, 2), (F(0),)), Scenario(F(1, 2), (F(2),)))
    operator = ((F(1),),)
    a, b = observed_law(continuous, operator, (0,)), observed_law(burst, operator, (0,))
    assert (
        sum(x[0] * p for x, p in a.items()) == sum(x[0] * p for x, p in b.items()) == 1
    )
    assert total_variation(a, b) == 1
    assert total_variation(b, observed_law(burst, operator, (0,))) == 0


def test_global_slice_design_mixing_and_missed_event() -> None:
    null = (Scenario(F(1), (F(0), F(0))),)
    early = (Scenario(F(1, 2), (F(0), F(0))), Scenario(F(1, 2), (F(2), F(0))))
    late = (Scenario(F(1, 2), (F(0), F(0))), Scenario(F(1, 2), (F(0), F(2))))
    operator = ((F(1), F(0)), (F(0), F(1)), (F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)))
    assert (
        total_variation(
            observed_law(null, operator, (0,)), observed_law(late, operator, (0,))
        )
        == 0
    )
    assert optimal_slices(null, (early, late), operator, 1) == (F(1, 2), ((2,), (3,)))
    with pytest.raises(ValueError, match="budget"):
        optimal_slices(null, (early, late), operator, 5)
    with pytest.raises(ValueError):
        observed_law((Scenario(F(1, 2), (F(1), F(2))),), operator, (0,))
    with pytest.raises(ValueError, match="slices"):
        observed_law(null, operator, (cast(int, []),))
