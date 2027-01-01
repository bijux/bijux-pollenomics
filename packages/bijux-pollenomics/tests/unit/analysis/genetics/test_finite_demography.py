"""Exact synthetic demographic controls, with no historical calibration."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.genetics.finite_demography import (
    Population,
    census_candidates,
    next_generation_sample_law,
)


def test_same_complete_genetic_law_allows_different_census_densities() -> None:
    small = Population(effective_size=2, census=10, area=F(10), initial_derived=2)
    large = Population(effective_size=2, census=100, area=F(10), initial_derived=2)
    small_law = next_generation_sample_law(small, 2)
    assert small_law == next_generation_sample_law(large, 2)
    assert sum(small_law, F(0)) == 1
    # This is the complete distribution of the number of derived copies,
    # not merely an equality of mean heterozygosities.
    assert small_law == (F(1, 4), F(1, 2), F(1, 4))
    assert small.density == 1 and large.density == 10
    assert small_law[1] == F(1, 2)
    assert census_candidates((small, large), lower=9, upper=101) == (small, large)
    assert census_candidates((small, large), lower=9, upper=11) == (small,)


def test_invalid_physical_and_sampling_inputs_are_refused() -> None:
    with pytest.raises(ValueError, match="invalid"):
        Population(effective_size=2, census=1, area=F(1), initial_derived=1)
    with pytest.raises(ValueError, match="invalid"):
        Population(effective_size=2, census=2, area=F(0), initial_derived=1)
    population = Population(effective_size=2, census=2, area=F(1), initial_derived=0)
    assert next_generation_sample_law(population, 2) == (F(1), F(0), F(0))
    with pytest.raises(ValueError, match="sample size"):
        next_generation_sample_law(population, 5)
