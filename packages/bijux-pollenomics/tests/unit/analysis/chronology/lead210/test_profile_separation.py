"""Admissible profile overlap and exact finite global separation."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.lead210.profile_separation import (
    Model,
    compatible_models,
    minimum_distinguishable_contrast,
    rate_separations,
)
from bijux_pollenomics.analysis.chronology.sediment_transport import profile


def test_distinct_mixing_and_rate_models_share_both_sampled_values() -> None:
    unmixed = Model((F(1, 2), F(1, 2)), F(0), 0, F(1))
    mixed = Model((F(1, 2), F(1)), F(1, 2), 3, F(7, 9))
    control = Model((F(1, 2), F(2)), F(0), 0, F(1))
    shared = (F(1, 3), F(1, 9))
    assert (
        profile(
            unmixed.velocities,
            unmixed.diffusivity,
            unmixed.mixing_edges,
            F(1),
            unmixed.surface,
        )
        == shared
    )
    assert (
        profile(
            mixed.velocities, mixed.diffusivity, mixed.mixing_edges, F(1), mixed.surface
        )
        == shared
    )
    comparisons = rate_separations((unmixed, mixed, control), F(1), (0, 1), F(0))
    assert comparisons[0].squared_distance == 0
    assert not comparisons[0].distinguishable
    assert all(item.distinguishable for item in comparisons[1:])
    assert [item.squared_distance for item in comparisons] == [
        F(0),
        F(1, 324),
        F(1, 324),
    ]
    assert minimum_distinguishable_contrast(comparisons) == 1
    assert compatible_models((unmixed, mixed, control), F(1), (0, 1), shared, F(0)) == (
        unmixed,
        mixed,
    )
    assert (
        compatible_models((unmixed, mixed, control), F(1), (0, 1), (F(9), F(9)), F(0))
        == ()
    )
    assert (
        compatible_models((unmixed, mixed, control), F(1), (0, 1), None, F(0)) is None
    )


def test_noise_balls_and_unqualified_input() -> None:
    a = Model((F(1),), F(0), 0, F(1))
    b = Model((F(2),), F(0), 0, F(1))
    separation = rate_separations((a, b), F(1), (0,), F(1, 144))[0]
    assert separation.squared_distance == F(1, 36)
    assert not separation.distinguishable
    assert rate_separations((a, b), F(1), (0,), F(0))[0].distinguishable
    with pytest.raises(ValueError):
        rate_separations((), F(1), (0,), F(0))
