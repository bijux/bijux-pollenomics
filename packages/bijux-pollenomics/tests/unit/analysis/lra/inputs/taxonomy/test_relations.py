"""Synthetic controls for taxon relation and crosswalk semantics."""

from dataclasses import replace
from itertools import product

import pytest

from bijux_pollenomics.analysis.lra.inputs.taxonomy.crosswalk import (
    Crosswalk,
    CrosswalkEntry,
    compare_crosswalks,
    evaluate_crosswalk,
)
from bijux_pollenomics.analysis.lra.inputs.taxonomy.relations import (
    Hierarchy,
    Relation,
    RelationKind,
)


def hierarchy() -> Hierarchy:
    """A declared example, not an asserted biological classification."""
    return Hierarchy(
        source="synthetic-qualified-hierarchy",
        version="2027-01",
        names=("cereal", "grain", "grain-alias", "grass", "wild-grass", "forb"),
        relations=(
            Relation(
                "grain", RelationKind.EXACT_SYNONYM, "grain-alias", "example", "1"
            ),
            Relation("grain", RelationKind.INCLUDED_IN, "cereal", "example", "1"),
            Relation("cereal", RelationKind.SIMILAR_TO, "grass", "example", "1"),
            Relation("grass", RelationKind.SIMILAR_TO, "wild-grass", "example", "1"),
            Relation(
                "forb", RelationKind.ECOLOGICAL_ASSOCIATION, "cereal", "example", "1"
            ),
        ),
        categories=(("cereal", "cereal"), ("wild-grass", "non-cereal")),
    )


def entry(
    name: str, *targets: str, relation: RelationKind = RelationKind.EXACT_SYNONYM
) -> CrosswalkEntry:
    return CrosswalkEntry(name, relation, targets)


def make_crosswalk(
    source: str,
    version: str,
    entries: tuple[CrosswalkEntry, ...],
    *,
    graph: Hierarchy | None = None,
) -> Crosswalk:
    graph = graph if graph is not None else hierarchy()
    return Crosswalk(
        source, version, graph.source, graph.version, graph.fingerprint(), entries
    )


def test_synonym_and_child_inclusion_have_distinct_direction() -> None:
    graph = hierarchy()
    assert graph.synonyms("grain") == {"grain", "grain-alias"}
    assert graph.category_candidates("grain-alias") == {"cereal"}
    assert graph.synonyms("grain") != graph.synonyms("cereal")
    assert graph.category_candidates("cereal") == {"cereal"}
    assert graph.category_candidates("forb") == set()


def test_similarity_closure_would_wrongly_classify_non_cereal() -> None:
    graph = hierarchy()
    # An intentionally incorrect undirected similarity traversal reaches wild-grass.
    adjacent = {
        "cereal": {"grass"},
        "grass": {"cereal", "wild-grass"},
        "wild-grass": {"grass"},
    }
    reached = {"cereal"}
    for _ in range(2):
        reached |= {other for name in reached for other in adjacent[name]}
    assert "wild-grass" in reached
    assert graph.category_candidates("wild-grass") == {"non-cereal"}
    assert "cereal" not in graph.category_candidates("wild-grass")


@pytest.mark.parametrize(
    "kind", [RelationKind.SIMILAR_TO, RelationKind.ECOLOGICAL_ASSOCIATION]
)
def test_uncertain_crosswalk_relation_never_establishes_identity(
    kind: RelationKind,
) -> None:
    walk = make_crosswalk("synthetic", "v1", (entry("x", "cereal", relation=kind),))
    result = evaluate_crosswalk(hierarchy(), walk, {"x": 3})
    assert result.category_counts == ()
    assert result.unresolved_count == 3
    assert result.lineage == (
        ("x", 3, kind.value, ("cereal",), ("cereal",), "unresolved"),
    )


def test_child_to_parent_crosswalk_uses_declared_universal_category() -> None:
    walk = make_crosswalk(
        "synthetic", "v1", (entry("x", "cereal", relation=RelationKind.INCLUDED_IN),)
    )
    result = evaluate_crosswalk(hierarchy(), walk, {"x": 3})
    assert result.category_counts == (("cereal", 3),)
    assert result.unresolved_count == 0


def test_conflicting_categories_and_unspecified_names_remain_unresolved() -> None:
    graph = replace(
        hierarchy(), categories=(("cereal", "cereal"), ("grain-alias", "other"))
    )
    walk = make_crosswalk(
        "synthetic-observations", "v1", (entry("x", "grain"), entry("y")), graph=graph
    )
    result = evaluate_crosswalk(graph, walk, {"x": 3, "y": 2, "not-mapped": 4})
    assert result.category_counts == ()
    assert result.unresolved_count == 9
    assert result.lineage == (
        ("not-mapped", 4, None, (), (), "unresolved"),
        ("x", 3, "exact_synonym", ("grain",), ("cereal", "other"), "unresolved"),
        ("y", 2, "exact_synonym", (), (), "unresolved"),
    )
    assert (result.source, result.crosswalk_version) == ("synthetic-observations", "v1")
    assert (result.hierarchy_source, result.hierarchy_version) == (
        "synthetic-qualified-hierarchy",
        "2027-01",
    )
    assert result.hierarchy_relations == graph.relations
    assert result.hierarchy_categories == graph.categories


def test_alternative_with_unknown_category_is_not_assigned() -> None:
    walk = make_crosswalk("synthetic", "v1", (entry("x", "grain", "forb"),))
    result = evaluate_crosswalk(hierarchy(), walk, {"x": 6})
    assert result.category_counts == ()
    assert result.unresolved_count == 6
    assert result.lineage == (
        ("x", 6, "exact_synonym", ("grain", "forb"), ("cereal",), "unresolved"),
    )


def test_version_change_alone_can_create_an_apparent_category_trend() -> None:
    graph = hierarchy()
    before = make_crosswalk("synthetic-observations", "v1", (entry("type-x", "grain"),))
    after = make_crosswalk(
        "synthetic-observations", "v2", (entry("type-x", "wild-grass"),)
    )
    left, right, changed = compare_crosswalks(graph, before, after, {"type-x": 7})
    assert left.category_counts == (("cereal", 7),)
    assert right.category_counts == (("non-cereal", 7),)
    assert changed
    assert left.unresolved_count == right.unresolved_count == 0
    with pytest.raises(ValueError, match="version"):
        compare_crosswalks(graph, before, replace(after, version="v1"), {"type-x": 7})


def test_exact_synonym_change_preserves_the_category() -> None:
    graph = hierarchy()
    before = make_crosswalk("synthetic-observations", "v1", (entry("x", "grain"),))
    after = make_crosswalk("synthetic-observations", "v2", (entry("x", "grain-alias"),))
    left, right, changed = compare_crosswalks(graph, before, after, {"x": 4})
    assert left.category_counts == right.category_counts == (("cereal", 4),)
    assert left.unresolved_count == right.unresolved_count == 0
    assert left.lineage[0][-1] == right.lineage[0][-1] == "category_resolved"
    assert not changed


def test_crosswalk_entry_order_is_not_a_different_version() -> None:
    before = make_crosswalk(
        "synthetic", "v1", (entry("x", "grain", "grain-alias"), entry("y", "forb"))
    )
    after = make_crosswalk(
        "synthetic", "v1", (entry("y", "forb"), entry("x", "grain-alias", "grain"))
    )
    left, right, changed = compare_crosswalks(hierarchy(), before, after, {"x": 1})
    assert left.category_counts == right.category_counts == (("cereal", 1),)
    assert not changed


def test_zero_observations_do_not_create_a_category_change() -> None:
    before = make_crosswalk("synthetic", "v1", (entry("x", "grain"),))
    after = make_crosswalk("synthetic", "v2", (entry("x", "wild-grass"),))
    left, right, changed = compare_crosswalks(hierarchy(), before, after, {"x": 0})
    assert left.category_counts == right.category_counts == ()
    assert not changed


@pytest.mark.parametrize("field", ["hierarchy_source", "hierarchy_version"])
def test_crosswalk_rejects_a_different_hierarchy_identity(field: str) -> None:
    walk = make_crosswalk("synthetic", "v1", (entry("x", "grain"),))
    with pytest.raises(ValueError, match="hierarchy identity"):
        evaluate_crosswalk(hierarchy(), replace(walk, **{field: "other"}), {})


def test_crosswalk_rejects_changed_assertions_under_same_hierarchy_label() -> None:
    graph = hierarchy()
    walk = make_crosswalk("synthetic", "v1", (entry("x", "grain"),), graph=graph)
    changed = replace(graph, categories=(("cereal", "non-cereal"),))
    assert (changed.source, changed.version) == (graph.source, graph.version)
    with pytest.raises(ValueError, match="hierarchy assertions"):
        evaluate_crosswalk(changed, walk, {"x": 1})


def test_hierarchy_fingerprint_ignores_assertion_order() -> None:
    graph = hierarchy()
    reordered = replace(
        graph,
        names=tuple(reversed(graph.names)),
        relations=tuple(reversed(graph.relations)),
        categories=tuple(reversed(graph.categories)),
    )
    assert graph.fingerprint() == reordered.fingerprint()


def test_counts_are_conserved_for_every_finite_control() -> None:
    graph = hierarchy()
    walk = make_crosswalk(
        "synthetic-observations",
        "v1",
        (
            entry("resolved", "grain", "grain-alias"),
            entry("conflict", "grain", "wild-grass"),
        ),
    )
    for a, b, c in product(range(4), repeat=3):
        result = evaluate_crosswalk(
            graph, walk, {"resolved": a, "conflict": b, "unmapped": c}
        )
        assert dict(result.category_counts).get("cereal", 0) == a
        assert result.unresolved_count == b + c
        assert (
            sum(value for _, value in result.category_counts) + result.unresolved_count
            == a + b + c
        )


def test_conflicting_categories_remain_alternatives_for_existing_allocator() -> None:
    from bijux_pollenomics.analysis.lra.inputs.taxon_allocations import (
        SourceCategory,
        enumerate_allocations,
    )

    walk = make_crosswalk("synthetic", "v1", (entry("x", "grain", "wild-grass"),))
    result = evaluate_crosswalk(hierarchy(), walk, {"x": 3})
    assert result.unresolved_count == 3
    source, count, _, _, alternatives, decision = result.lineage[0]
    assert decision == "unresolved"
    witnesses = enumerate_allocations(
        (SourceCategory(source, count, (source,), alternatives),),
        ("cereal", "non-cereal"),
    )
    assert {witness.target_counts for witness in witnesses} == {
        (0, 3),
        (1, 2),
        (2, 1),
        (3, 0),
    }


def test_unknown_targets_invalid_counts_and_inclusion_cycles_refuse() -> None:
    graph = hierarchy()
    walk = make_crosswalk("synthetic", "v1", (entry("x", "missing"),))
    with pytest.raises(ValueError, match="undeclared"):
        evaluate_crosswalk(graph, walk, {})
    with pytest.raises(ValueError, match="nonnegative integer"):
        evaluate_crosswalk(graph, make_crosswalk("synthetic", "v1", ()), {"x": True})
    with pytest.raises(ValueError, match="cycle"):
        replace(
            graph,
            relations=graph.relations
            + (Relation("cereal", RelationKind.INCLUDED_IN, "grain", "example", "1"),),
        )
    with pytest.raises(ValueError, match="provenance"):
        replace(
            graph,
            relations=(
                Relation("grain", RelationKind.EXACT_SYNONYM, "grain-alias", "", "1"),
            ),
        )


def test_mutable_or_untyped_assertion_inputs_are_refused() -> None:
    with pytest.raises(ValueError, match="version and distinct"):
        replace(hierarchy(), names=["cereal"])
    with pytest.raises(ValueError, match="source and version"):
        make_crosswalk("synthetic", "v1", [entry("x", "grain")])
    with pytest.raises(ValueError, match="targets"):
        CrosswalkEntry("x", RelationKind.EXACT_SYNONYM, ["grain"])
    with pytest.raises(ValueError, match="relation kind"):
        CrosswalkEntry("x", "similar_to", ("grain",))
