"""Check source reachability and cycle refusal on bounded graph traversals."""

from __future__ import annotations

from typing import Literal

import pytest

from bijux_pollenomics.provenance import (
    ArtifactInput,
    ArtifactReference,
    ReleaseEvidenceError,
)
from bijux_pollenomics.provenance.release_evidence.artifacts import (
    _reject_cycles,
    _source_ancestor_flags,
)

_DIGEST = "sha256:" + "0" * 64


def _node(
    identity: str,
    *parents: str,
    role: Literal[
        "source_snapshot", "source_receipt", "generated_output", "producer"
    ] = "producer",
) -> ArtifactInput:
    return ArtifactInput(
        identity=identity,
        role=role,
        path=identity,
        media_type="application/json",
        schema_version="1",
        parents=tuple(ArtifactReference(parent, _DIGEST) for parent in parents),
        config_digests=(),
        producer_digest=None,
        output_digest=_DIGEST,
    )


class _CountingGraph(dict[str, ArtifactInput]):
    def __init__(self, nodes: dict[str, ArtifactInput]) -> None:
        super().__init__(nodes)
        self.reads = 0

    def __getitem__(self, key: str) -> ArtifactInput:
        self.reads += 1
        return super().__getitem__(key)


def test_shared_diamonds_and_outputs_have_linear_node_visits() -> None:
    nodes = {
        "unrelated": _node("unrelated"),
        "source": _node("source", role="source_receipt"),
    }
    previous: tuple[str, ...] = ("unrelated",)
    for depth in range(30):
        left, right = f"left-{depth}", f"right-{depth}"
        nodes[left] = _node(left, *previous)
        nodes[right] = _node(right, *previous)
        previous = (left, right)
    nodes["unreachable"] = _node("unreachable", *previous, role="generated_output")
    nodes["reachable"] = _node(
        "reachable", *previous, "source", role="generated_output"
    )
    graph = _CountingGraph(nodes)
    order = _reject_cycles(graph)
    flags = _source_ancestor_flags(graph, order)
    assert flags["source"] and flags["reachable"]
    assert not flags["unrelated"] and not flags["unreachable"]
    assert len(order) == len(nodes) == len(set(order))
    assert graph.reads <= 2 * len(nodes)


def test_deep_chain_and_cycle_are_handled_without_recursion() -> None:
    nodes = {"0": _node("0", role="source_snapshot")}
    for index in range(1, 2000):
        nodes[str(index)] = _node(str(index), str(index - 1))
    order = _reject_cycles(nodes)
    assert _source_ancestor_flags(nodes, order)["1999"]
    nodes["0"] = _node("0", "1999", role="source_snapshot")
    with pytest.raises(ReleaseEvidenceError, match="artifact lineage cycle at"):
        _reject_cycles(nodes)


def test_source_nodes_are_sources_even_with_non_source_parents() -> None:
    nodes = {
        "parent": _node("parent"),
        "receipt": _node("receipt", "parent", role="source_receipt"),
        "output": _node("output", "receipt", role="generated_output"),
    }
    flags = _source_ancestor_flags(nodes, _reject_cycles(nodes))
    assert flags == {"parent": False, "receipt": True, "output": True}
