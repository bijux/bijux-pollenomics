"""Adverse cases for source ancestry and independence boundaries."""

import pytest

from bijux_pollenomics_dev.source_completion.land_use.ancestry.graph import (
    Source,
    assess_lineage,
    require_claim,
    validation_disposition,
)


def test_indirect_shared_input_is_not_independent() -> None:
    nodes = (
        Source("pollen", "observation", (), True),
        Source("regional", "model", ("pollen",), True),
        Source("alias", "model", ("regional",), True),
        Source("openland", "model", ("alias",), False),
    )
    result = assess_lineage(nodes, "regional", "openland", reference_reviewed=True)
    assert result.decision == "dependent"
    assert result.shared == ("pollen", "regional")
    assert result.unresolved == ("openland",)
    with pytest.raises(ValueError, match="reviewed disjoint"):
        require_claim(result, independent_validation=True)
    require_claim(result, independent_validation=False)


def test_disconnected_reference_requires_complete_review() -> None:
    nodes = (
        Source("pollen", "observation", (), True),
        Source("independent", "observation", (), True),
    )
    assert (
        assess_lineage(
            nodes, "pollen", "independent", reference_reviewed=False
        ).decision
        == "unresolved"
    )
    require_claim(
        assess_lineage(nodes, "pollen", "independent", reference_reviewed=True),
        independent_validation=True,
    )
    assert (
        assess_lineage(nodes, "pollen", "independent", reference_reviewed=True).decision
        == "disjoint_declared_lineage"
    )
    unknown = (nodes[0], Source("independent", "observation", (), False))
    assert (
        assess_lineage(
            unknown, "pollen", "independent", reference_reviewed=True
        ).decision
        == "unresolved"
    )


def test_refuses_unknown_duplicate_and_cyclic_identities() -> None:
    duplicate = (Source("a", "model", (), True), Source("a", "prior", (), True))
    with pytest.raises(ValueError):
        assess_lineage(duplicate, "a", "a", reference_reviewed=True)
    missing = (Source("a", "model", ("missing",), True),)
    with pytest.raises(ValueError):
        assess_lineage(missing, "a", "a", reference_reviewed=True)
    cycle = (Source("a", "model", ("b",), True), Source("b", "model", ("a",), True))
    with pytest.raises(ValueError, match="Cyclic"):
        assess_lineage(cycle, "a", "b", reference_reviewed=True)


def test_review_flag_is_not_coerced() -> None:
    nodes = (Source("a", "observation", (), True), Source("b", "observation", (), True))
    with pytest.raises(ValueError, match="review status"):
        assess_lineage(nodes, "a", "b", reference_reviewed=1)  # type: ignore[arg-type]


def test_comparison_boundary_distinguishes_shared_unknown_and_qualified_support() -> (
    None
):
    nodes = (
        Source("parent", "model", (), True),
        Source("alias", "model", ("parent",), True),
        Source("openland", "model", ("alias",), False),
        Source("reference", "observation", (), True),
        Source("unknown", "observation", (), False),
    )
    shared = assess_lineage(nodes, "openland", "parent", reference_reviewed=True)
    assert (
        validation_disposition(shared, matched_support=True) == "withheld_shared_input"
    )
    unknown = assess_lineage(nodes, "parent", "unknown", reference_reviewed=True)
    assert (
        validation_disposition(unknown, matched_support=True)
        == "withheld_unresolved_ancestry"
    )
    disjoint = assess_lineage(nodes, "parent", "reference", reference_reviewed=True)
    assert (
        validation_disposition(disjoint, matched_support=False)
        == "withheld_unqualified_support"
    )
    assert (
        validation_disposition(disjoint, matched_support=True)
        == "conditional_on_declared_disjoint_lineage_and_matched_support"
    )
    require_claim(shared, independent_validation=False)
