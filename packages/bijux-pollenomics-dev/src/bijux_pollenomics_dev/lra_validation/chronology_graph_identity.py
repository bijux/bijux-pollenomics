"""Identify the source-reachable graph represented by chronology certificates."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GraphIdentity:
    """Layer-local node and edge identities on all source-reachable paths."""

    nodes: tuple[tuple[int, int], ...]
    edges: tuple[tuple[tuple[int, int], tuple[int, int]], ...]
    starts: tuple[tuple[int, int], ...]
    finals: tuple[tuple[int, int], ...]


def reachable_identity(
    nodes: list[tuple[int, int]],
    adjacency: list[list[int]],
    starts: list[int],
    finals: list[int],
) -> GraphIdentity:
    """Project a certificate graph to nodes reachable from its supplied starts."""
    reachable = set(starts)
    pending = list(starts)
    while pending:
        node = pending.pop()
        for child in adjacency[node]:
            if child not in reachable:
                reachable.add(child)
                pending.append(child)
    return GraphIdentity(
        tuple(sorted(nodes[i] for i in reachable)),
        tuple(
            sorted(
                (nodes[i], nodes[j])
                for i in reachable
                for j in adjacency[i]
                if j in reachable
            )
        ),
        tuple(sorted(nodes[i] for i in starts)),
        tuple(sorted(nodes[i] for i in finals if i in reachable)),
    )
