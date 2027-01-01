"""Finite sampling laws under explicitly coupled uncertain sample times."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.genetics.finite_demography import (
    Population,
    joint_replicate_law,
    next_generation_sample_law,
    sample_law_at_generation,
    total_variation,
)


def test_exact_nonidentifiability_and_informative_sampling_control() -> None:
    first = Population(1, 10, F(10), 1)
    second = Population(2, 10, F(10), 2)
    times = ((1, 1, F(1, 2)), (2, 2, F(1, 2)))
    first_single = joint_replicate_law(first, 1, times)
    second_single = joint_replicate_law(second, 1, times)
    assert first_single == second_single == ((F(1, 4), F(1, 4)), (F(1, 4), F(1, 4)))
    assert total_variation(first_single, second_single) == 0
    # Larger samples separate the entire represented probability laws even
    # after integrating the same correlated joint date distribution.
    first_pair = joint_replicate_law(first, 2, times)
    second_pair = joint_replicate_law(second, 2, times)
    assert total_variation(first_pair, second_pair) == F(11, 128)
    # With equal priors, the least possible binary classification error is
    # (1-TV)/2 under this precisely declared finite experiment.
    assert (1 - total_variation(first_pair, second_pair)) / 2 == F(117, 256)
    assert sample_law_at_generation(second, 2, 1) == next_generation_sample_law(
        second, 2
    )


def test_time_support_and_probability_axes_are_validated() -> None:
    model = Population(2, 10, F(1), 2)
    with pytest.raises(ValueError, match="sampling times"):
        joint_replicate_law(model, 1, ((1, 2, F(1, 3)),))
    with pytest.raises(ValueError, match="generation"):
        sample_law_at_generation(model, 1, -1)
    with pytest.raises(ValueError, match="sum to one"):
        total_variation(((F(1, 2),),), ((F(1),),))
