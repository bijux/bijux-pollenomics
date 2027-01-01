"""Transitive target exclusion and incomplete-ancestry refusals."""

import pytest

from bijux_pollenomics.analysis.lra.observation.donors.ancestry import (
    DonorDecision,
    SourceNode,
    classify_donors,
)


def test_hidden_target_is_excluded_and_independent_candidate_retained() -> None:
    nodes = (
        SourceNode("raw-a", ("lake-a",), (), True),
        SourceNode("pooled", (), ("raw-a",), True),
        SourceNode("regional", (), ("pooled",), True),
        SourceNode("other", ("lake-b",), (), True),
        SourceNode("regional-independent", (), ("other",), True),
        SourceNode("unknown", (), (), False),
    )
    assert classify_donors(
        ("lake-a",), nodes, ("regional", "regional-independent", "unknown")
    ) == (
        DonorDecision("regional", "excluded", ("lake-a",)),
        DonorDecision("regional-independent", "candidate", ()),
        DonorDecision("unknown", "unresolved", ()),
    )
    assert classify_donors(("lake-a",), nodes, ("regional",))[0].status == "excluded"


def test_incomplete_parent_and_invalid_graph_are_refused() -> None:
    nodes = (
        SourceNode("partial", (), (), False),
        SourceNode("derived", (), ("partial",), True),
    )
    assert classify_donors(("target",), nodes, ("derived",))[0].status == "unresolved"
    ownerless = (SourceNode("empty", (), (), True),)
    assert classify_donors(("target",), ownerless, ("empty",))[0].status == "unresolved"
    mixed = (
        SourceNode("known", ("other",), (), True),
        SourceNode("ownerless", (), (), True),
        SourceNode("background", (), ("known", "ownerless"), True),
    )
    assert (
        classify_donors(("target",), mixed, ("background",))[0].status == "unresolved"
    )
    with pytest.raises(ValueError, match="declared"):
        classify_donors(
            ("target",), (SourceNode("broken", (), ("missing",), True),), ("broken",)
        )
    with pytest.raises(ValueError, match="acyclic"):
        classify_donors(
            ("target",),
            (SourceNode("a", (), ("b",), True), SourceNode("b", (), ("a",), True)),
            ("a",),
        )


def test_deep_product_chain_does_not_depend_on_recursion_limit() -> None:
    nodes = (SourceNode("root", ("target",), (), True),) + tuple(
        SourceNode(str(i), (), ("root" if i == 0 else str(i - 1),), True)
        for i in range(1200)
    )
    assert classify_donors(("target",), nodes, ("1199",))[0].status == "excluded"
