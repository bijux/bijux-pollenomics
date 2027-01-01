from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.vegetation.taxon_resolution.shared_mapping import (
    LabelCounts,
    MappingPolicy,
    paired_contrasts,
)


def test_ambiguous_label_policy_is_shared_and_can_reverse_direction() -> None:
    counts = (LabelCounts("qualified", 2, 3), LabelCounts("ambiguous", 10, 0))
    policies = (
        MappingPolicy("strict", ("qualified",)),
        MappingPolicy("broad", ("qualified", "ambiguous")),
    )
    result = paired_contrasts(counts, policies, 100, 100)
    assert [(r.policy, r.older, r.younger, r.difference) for r in result] == [
        ("strict", F(2, 100), F(3, 100), F(1, 100)),
        ("broad", F(12, 100), F(3, 100), F(-9, 100)),
    ]


def test_unqualified_roster_and_missing_denominators_are_refused() -> None:
    counts = (LabelCounts("grain", 2, 3),)
    policy = (MappingPolicy("p", ("grain",)),)
    with pytest.raises(ValueError):
        paired_contrasts(counts, policy, 0, 5)
    with pytest.raises(ValueError):
        paired_contrasts(counts + counts, policy, 10, 10)
    with pytest.raises(ValueError):
        paired_contrasts(counts, (MappingPolicy("p", ("unmapped",)),), 10, 10)
    with pytest.raises(ValueError):
        paired_contrasts(counts, policy, 1, 10)


def test_iterator_policy_roster_is_refused() -> None:
    with pytest.raises(ValueError):
        paired_contrasts(
            (LabelCounts("grain", 1, 1),), iter((MappingPolicy("p", ("grain",)),)), 1, 1
        )
