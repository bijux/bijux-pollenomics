"""Exact finite migration and drift probability-law controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.genetics.migration_drift import (
    Demography,
    mix,
    moments,
    observation_law,
)


def test_distinct_migration_rates_can_have_identical_full_law() -> None:
    no_migration = Demography(2, 1, F(0), F(1, 2))
    complete_migration = Demography(2, 1, F(1), F(1, 2))
    # At the first generation both have the same complete population law,
    # because their admitted donor and initial allele frequency coincide.
    assert observation_law(no_migration, 1, 2) == observation_law(
        complete_migration, 1, 2
    )
    assert no_migration.migration != complete_migration.migration


def test_named_migration_contrast_is_identified_in_a_declared_two_model_family() -> (
    None
):
    no = Demography(2, 1, F(0), F(1))
    yes = Demography(2, 1, F(1), F(1))
    assert observation_law(no, 1, 1) == (F(1, 2), F(1, 2))
    assert observation_law(yes, 1, 1) == (F(0), F(1))


def test_drift_moments_distinguish_sizes_at_two_generations() -> None:
    small = Demography(2, 1, F(0), F(0))
    large = Demography(4, 2, F(0), F(0))
    assert moments(small, 2) == (F(1, 2), F(7, 16))
    assert moments(large, 2) == (F(1, 2), F(23, 64))
    assert sum(observation_law(small, 2, 2)) == 1


def test_opposite_directed_histories_share_both_final_frequencies() -> None:
    # A -> B followed by B -> A; opposite history swaps the sources.
    first_b = mix(F(0), F(1), F(1, 2))
    final_a = mix(F(1), first_b, F(1))
    second_a = mix(F(0), F(1), F(1, 2))
    final_b = mix(F(1), second_a, F(1))
    assert (final_a, first_b) == (second_a, final_b) == (F(1, 2), F(1, 2))


def test_invalid_inputs_refused() -> None:
    with pytest.raises(ValueError):
        Demography(2, 1, F(3, 2), F(1, 2))
    with pytest.raises(ValueError):
        observation_law(Demography(2, 1, F(0), F(0)), -1, 1)
    with pytest.raises(ValueError):
        mix(F(0), F(1), F(-1))
