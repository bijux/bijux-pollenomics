"""Fixed event universes make active-component comparisons interpretable."""

from dataclasses import replace

import pytest

from bijux_pollenomics.analysis.propagation.graph.components import account_components
from bijux_pollenomics.analysis.propagation.network import evaluate_propagation_pair

from ..network.support import event


def test_disjoint_edge_can_increase_active_count_but_not_fixed_universe_count() -> None:
    a, b, c, d = (
        event(name, younger_bp=age, older_bp=age)
        for name, age in (("a", 5600), ("b", 5500), ("c", 5600), ("d", 5500))
    )
    ab, cd = evaluate_propagation_pair(a, b), evaluate_propagation_pair(c, d)
    ids = tuple(item.event_id for item in (a, b, c, d))
    first = account_components(ids, (ab,))
    second = account_components(ids, (ab, cd))
    assert (first.active_components, first.isolated_events, first.full_components) == (
        1,
        2,
        3,
    )
    assert (
        second.active_components,
        second.isolated_events,
        second.full_components,
    ) == (2, 0, 2)
    assert account_components(ids, ()).full_components == 4
    assert account_components((), ()).full_components == 0
    excluded = replace(ab, candidate_status="excluded_spatial")
    assert account_components(ids, (excluded,)).active_components == 0
    with pytest.raises(ValueError, match="status"):
        account_components(ids, (replace(ab, candidate_status="unknown"),))
    with pytest.raises(ValueError, match="universe"):
        account_components(ids[:1], (ab,))
    with pytest.raises(ValueError, match="distinct"):
        account_components((ids[0], ids[0]), ())


def test_single_pass_edges_are_retained_for_component_count() -> None:
    a, b, c, d = (
        event(name, younger_bp=age, older_bp=age)
        for name, age in (("a", 5600), ("b", 5500), ("c", 5600), ("d", 5500))
    )
    ab, cd = evaluate_propagation_pair(a, b), evaluate_propagation_pair(c, d)
    result = account_components(
        (item.event_id for item in (a, b, c, d)), iter((ab, cd))
    )
    assert (
        result.active_components,
        result.isolated_events,
        result.full_components,
    ) == (2, 0, 2)
    with pytest.raises(ValueError, match="status"):
        account_components(
            (item.event_id for item in (a, b)),
            iter((replace(ab, candidate_status="unknown"),)),
        )
