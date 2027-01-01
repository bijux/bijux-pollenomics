"""Exact synthetic source-to-target taxon conservation controls."""

import pytest

from bijux_pollenomics.analysis.lra.inputs.taxon_allocations import (
    SourceCategory,
    enumerate_allocations,
    target_extrema,
)


def test_split_source_and_unique_mapping_keep_integer_lineage_and_witnesses() -> None:
    sources = (
        SourceCategory("native-group", 2, ("atom-a",), ("cereal", "grass")),
        SourceCategory("native-unique", 1, ("atom-b",), ("grass",)),
    )
    witnesses = enumerate_allocations(sources, ("cereal", "grass"))
    assert {w.target_counts for w in witnesses} == {(0, 3), (1, 2), (2, 1)}
    for witness in witnesses:
        assert tuple(map(sum, witness.source_allocations)) == (2, 1)
        assert sum(witness.target_counts) == 3
        assert all(
            type(value) is int for row in witness.source_allocations for value in row
        )
    low, high = target_extrema(sources, ("cereal", "grass"), 0)
    assert (low.target_counts[0], high.target_counts[0]) == (0, 2)
    assert high.source_allocations == ((2, 0), (0, 1))


def test_overlap_and_infeasible_target_constraints_are_not_silenced() -> None:
    parent = SourceCategory("parent", 2, ("grain-a", "grain-b"), ("cereal", "grass"))
    child = SourceCategory("child", 1, ("grain-a",), ("cereal",))
    with pytest.raises(ValueError, match="overlapping"):
        enumerate_allocations((parent, child), ("cereal", "grass"))
    assert not enumerate_allocations(
        (parent,), ("cereal", "grass"), target_bounds=((3, 3), (0, 2))
    )
    with pytest.raises(ValueError, match="nonempty feasible"):
        target_extrema(
            (parent,), ("cereal", "grass"), 0, target_bounds=((3, 3), (0, 2))
        )
    with pytest.raises(ValueError, match="undeclared target"):
        enumerate_allocations((child,), ("grass",))
    with pytest.raises(ValueError, match="nonnegative integer"):
        SourceCategory("invalid", True, ("atom",), ("grass",))


def test_bounded_enumeration_refuses_large_space_before_allocation() -> None:
    source = SourceCategory("large", 100_000, ("atom",), ("a", "b", "c"))
    with pytest.raises(ValueError, match="enumeration limit"):
        enumerate_allocations((source,), ("a", "b", "c"))


def test_independent_certificate_rejects_corrupt_lineage() -> None:
    from bijux_pollenomics.analysis.lra.inputs.taxon_allocations import (
        AllocationWitness,
        verify_allocation,
    )

    source = SourceCategory("native", 2, ("atom",), ("cereal",))
    targets = ("cereal", "grass")
    witnesses = enumerate_allocations((source,), targets)
    for witness in witnesses:
        verify_allocation((source,), targets, witness)
    with pytest.raises(ValueError, match="conserve"):
        verify_allocation((source,), targets, AllocationWitness((1, 0), ((1, 0),)))
    with pytest.raises(ValueError, match="disallowed"):
        verify_allocation((source,), targets, AllocationWitness((1, 1), ((1, 1),)))
    with pytest.raises(ValueError, match="do not match"):
        verify_allocation((source,), targets, AllocationWitness((0, 2), ((2, 0),)))


def test_nested_aggregate_is_checked_but_not_double_counted() -> None:
    from bijux_pollenomics.analysis.lra.inputs.taxon_allocations import (
        reconcile_nested_categories,
    )

    parent = SourceCategory("parent", 3, ("a", "b"), ("cereal", "grass"))
    child_a = SourceCategory("a", 1, ("a",), ("cereal", "grass"))
    child_b = SourceCategory("b", 2, ("b",), ("grass",))
    partition = reconcile_nested_categories(
        (parent, child_a, child_b), retained_ids=("a", "b")
    )
    witnesses = enumerate_allocations(partition, ("cereal", "grass"))
    assert {w.target_counts for w in witnesses} == {(0, 3), (1, 2)}
    with pytest.raises(ValueError, match="count conflicts"):
        reconcile_nested_categories(
            (
                SourceCategory("parent", 4, ("a", "b"), ("cereal", "grass")),
                child_a,
                child_b,
            ),
            retained_ids=("a", "b"),
        )
    with pytest.raises(ValueError, match="exactly cover"):
        reconcile_nested_categories((parent, child_a, child_b), retained_ids=("a",))
    with pytest.raises(ValueError, match="disjoint"):
        reconcile_nested_categories(
            (parent, child_a, child_b), retained_ids=("parent", "a")
        )


def test_extrema_enumerate_the_declared_complete_constraint_region() -> None:
    sources = (
        SourceCategory("split", 2, ("a",), ("cereal", "grass")),
        SourceCategory("grass", 1, ("b",), ("grass",)),
    )
    lower, upper = target_extrema(
        sources, ("cereal", "grass"), 0, target_bounds=((1, 1), (2, 2))
    )
    assert lower.target_counts == upper.target_counts == (1, 2)
    with pytest.raises(ValueError, match="declared target"):
        target_extrema(sources, ("cereal", "grass"), 2)
