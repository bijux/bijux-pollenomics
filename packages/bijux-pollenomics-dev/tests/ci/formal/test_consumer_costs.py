"""Stable consumer scheduling without weakening exact coverage."""

import pytest

from bijux_pollenomics_dev.ci.formal import consumer_shards
from bijux_pollenomics_dev.ci.formal.consumer_costs import CONSUMER_COST_HINTS


def test_costs_are_positive_exact_nodes() -> None:
    assert CONSUMER_COST_HINTS
    assert all(
        consumer_shards._node(node) and type(cost) is int and cost > 0
        for node, cost in CONSUMER_COST_HINTS.items()
    )


def test_weighted_plan_preserves_coverage_order_and_ownership(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nodes = tuple(f"tests/case_{index}.py::test_case" for index in range(12))
    monkeypatch.setattr(
        consumer_shards,
        "CONSUMER_COST_HINTS",
        {nodes[1]: 90, nodes[4]: 80, nodes[7]: 70, "tests/removed.py::test_old": 999},
    )
    plan = consumer_shards.build_plan(
        head="a" * 40,
        receipt_sha256="b" * 64,
        nodes=nodes,
        required=(nodes[1], nodes[4], nodes[7]),
        checkers=(
            (nodes[1], "/checker/a"),
            (nodes[4], "/checker/b"),
            (nodes[7], "/checker/c"),
        ),
        shard_count=3,
    )
    assert consumer_shards.parse_plan(consumer_shards.encode_plan(plan)) == plan
    assert (
        len(
            {
                index
                for index, group in enumerate(plan.assignments)
                if any(node in group for node in (nodes[1], nodes[4], nodes[7]))
            }
        )
        == 3
    )
    assert sum(map(len, plan.assignments)) == len(nodes)
    assert set().union(*map(set, plan.assignments)) == set(nodes)
    assert all(
        tuple(sorted(group, key=nodes.index)) == group for group in plan.assignments
    )
    for node, _ in plan.checkers:
        assert sum(node in group for group in plan.assignments) == 1
