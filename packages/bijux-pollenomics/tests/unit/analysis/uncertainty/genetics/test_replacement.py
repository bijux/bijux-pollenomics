"""Exact finite controls for ascertainment, drift and related sampling."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.genetics.replacement import (
    SamplingModel,
    equal_prior_error,
    genotype_cluster_law,
    minimum_separation,
    observation_law,
)


def test_selection_can_erase_a_population_difference() -> None:
    c = SamplingModel("continuity", Q(1, 3), Q(1, 2), Q(1), Q(1, 5), 1)
    r = SamplingModel("replacement", Q(2, 3), Q(1), Q(1, 2), Q(1, 5), 1)
    assert observation_law(c) == observation_law(r) == (Q(1, 5), Q(2, 5), Q(2, 5))
    assert minimum_separation((c,), (r,)) == (
        Q(0),
        Q(1, 2),
        "continuity",
        "replacement",
    )
    no_selection_c = SamplingModel("c", Q(1, 3), Q(1), Q(1), Q(1, 5), 1)
    no_selection_r = SamplingModel("r", Q(2, 3), Q(1), Q(1), Q(1, 5), 1)
    assert minimum_separation((no_selection_c,), (no_selection_r,))[:2] == (
        Q(4, 15),
        Q(11, 30),
    )
    zero_support = SamplingModel("none", Q(1, 2), Q(0), Q(0), Q(0), 1)
    with pytest.raises(ValueError, match="zero support"):
        observation_law(zero_support)
    with pytest.raises(ValueError, match="nonempty"):
        minimum_separation((), (r,))


def test_drift_nuisance_and_sample_time_change_the_bound() -> None:
    c1 = SamplingModel("no-drift", Q(1, 3), Q(1), Q(1), Q(1, 5), 2)
    c2 = SamplingModel("drift", Q(1, 2), Q(1), Q(1), Q(1, 5), 2)
    r = SamplingModel("replacement", Q(2, 3), Q(1), Q(1), Q(1, 5), 2)
    assert minimum_separation((c1,), (r,), require_equal_time=True)[:2] == (
        Q(4, 15),
        Q(11, 30),
    )
    assert minimum_separation((c1, c2), (r,), require_equal_time=True) == (
        Q(2, 15),
        Q(13, 30),
        "drift",
        "replacement",
    )


def test_related_observations_do_not_equal_independent_contexts() -> None:
    c_related = genotype_cluster_law(Q(1, 3), 3, independent_contexts=False)
    r_related = genotype_cluster_law(Q(2, 3), 3, independent_contexts=False)
    c_independent = genotype_cluster_law(Q(1, 3), 3, independent_contexts=True)
    r_independent = genotype_cluster_law(Q(2, 3), 3, independent_contexts=True)
    assert equal_prior_error(c_related, r_related) == Q(1, 3)
    assert equal_prior_error(c_independent, r_independent) == Q(7, 27)


def test_unavailable_genotypes_and_unknown_cluster_design() -> None:
    fully_missing = SamplingModel("missing", Q(1, 3), Q(1), Q(1), Q(1), 1)
    assert observation_law(fully_missing) == (Q(1), Q(0), Q(0))
    unmatched = SamplingModel("other-time", Q(2, 3), Q(1), Q(1), Q(0), 2)
    with pytest.raises(ValueError, match="time support"):
        minimum_separation((fully_missing,), (unmatched,), require_equal_time=True)
    with pytest.raises(ValueError, match="sampling law"):
        genotype_cluster_law(Q(1, 3), 3, independent_contexts=None)  # type: ignore[arg-type]
