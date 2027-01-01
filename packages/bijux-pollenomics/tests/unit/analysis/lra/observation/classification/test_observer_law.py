"""Exact controls for observer dependence and cereal-presence decisions."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.classification.observer_law import (
    ObserverScenario,
    all_positive_size,
    contrast_bounds,
    count_probability,
    identify_reference,
    joint_law,
)


def test_shared_bias_cannot_identify_composition_or_contrast() -> None:
    perfect = ((Q(0), Q(1)),) * 2
    symmetric = ((Q(1, 4), Q(3, 4)),) * 2
    a = ObserverScenario("anchor", Q(3, 8), Q(1, 2), perfect, "shared")
    b = ObserverScenario("biased", Q(1, 4), Q(1, 2), symmetric, "shared")
    old = joint_law(a.old, a.observers, a.dependence)
    new = joint_law(a.new, a.observers, a.dependence)
    assert old == joint_law(b.old, b.observers, b.dependence)
    assert new == joint_law(b.new, b.observers, b.dependence)
    assert sum(p for _, p in old) == 1
    assert contrast_bounds((a, b), old, new) == (
        Q(1, 8),
        Q(1, 4),
        ("anchor",),
        ("biased",),
    )
    assert contrast_bounds((a, b), old[::-1], new[::-1]) == contrast_bounds(
        (a, b), old, new
    )
    with pytest.raises(ValueError, match="unique"):
        contrast_bounds((a, b), old + (old[0],), new)
    with pytest.raises(ValueError, match="every outcome"):
        contrast_bounds((a, b), old[:-1], new)
    assert contrast_bounds((a, b), old, new, Q(3, 8)) == (
        Q(1, 8),
        Q(1, 8),
        ("anchor",),
        ("anchor",),
    )
    assert contrast_bounds((a, b), old, new, Q(0)) is None


def test_observer_dependence_and_zero_boundaries() -> None:
    assert joint_law(Q(1, 2), ((Q(0), Q(1)),), "independent") == joint_law(
        Q(1, 4), ((Q(1, 3), Q(1)),), "independent"
    )
    matrices = ((Q(1, 4), Q(3, 4)),) * 2
    independent = dict(joint_law(Q(1, 2), matrices, "independent"))
    shared = dict(joint_law(Q(1, 2), matrices, "shared"))
    assert independent[(0, 0)] + independent[(1, 1)] == Q(5, 8)
    assert shared[(0, 0)] + shared[(1, 1)] == 1
    assert joint_law(Q(0), ((Q(0), Q(1)),), "independent") == (
        ((0,), Q(1)),
        ((1,), Q(0)),
    )
    with pytest.raises(ValueError):
        joint_law(Q(1, 2), (), "independent")
    with pytest.raises(ValueError):
        joint_law(Q(1, 2), ((Q(0), Q(1)), (Q(1, 2), Q(1))), "shared")


def test_uniform_null_test_depends_on_independent_specimens() -> None:
    assert all_positive_size(2, Q(1, 4)) > Q(1, 20)
    assert all_positive_size(3, Q(1, 4)) == Q(1, 64)
    assert max(all_positive_size(3, q) for q in (Q(0), Q(1, 4))) == Q(1, 64)
    assert sum(count_probability(3, k, Q(1, 4)) for k in range(4)) == 1
    assert count_probability(3, 3, Q(1, 4)) == Q(1, 64)
    # Shared within-specimen labels do not supply independent replicate grains.
    assert Q(1, 4) > Q(1, 64)
    with pytest.raises(ValueError):
        all_positive_size(0, Q(1, 4))


def test_independent_truth_anchor_identifies_confusion_marginals() -> None:
    law = (
        (0, (0, 0), Q(3, 8)),
        (0, (0, 1), Q(0)),
        (0, (1, 0), Q(0)),
        (0, (1, 1), Q(1, 8)),
        (1, (0, 0), Q(1, 8)),
        (1, (0, 1), Q(0)),
        (1, (1, 0), Q(0)),
        (1, (1, 1), Q(3, 8)),
    )
    assert identify_reference(law) == (Q(1, 2), ((Q(1, 4), Q(3, 4)),) * 2)
    with pytest.raises(ValueError, match="both latent"):
        identify_reference(
            ((0, (0,), Q(1)), (0, (1,), Q(0)), (1, (0,), Q(0)), (1, (1,), Q(0)))
        )
    with pytest.raises(ValueError, match="every truth"):
        identify_reference(law[:-1])
    with pytest.raises(ValueError, match="unique"):
        identify_reference(law + (law[0],))
