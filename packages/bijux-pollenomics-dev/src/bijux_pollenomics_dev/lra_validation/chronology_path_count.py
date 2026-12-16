"""Check path-count tables for finite scored layered graphs."""

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess

from .chronology_graph_identity import GraphIdentity, reachable_identity


@dataclass(frozen=True, slots=True)
class CheckedPathCount:
    """Checker-accepted path count and source-reachable graph identity."""

    total: int
    graph: GraphIdentity


def checked_path_count(
    admitted: tuple[tuple[bool, ...], ...],
    successors: tuple[tuple[tuple[int, ...], ...], ...],
    checker: Path,
) -> int:
    """Count represented paths conditional on the supplied graph and checker."""
    return checked_path_count_with_identity(admitted, successors, checker).total


def checked_path_count_with_identity(
    admitted: tuple[tuple[bool, ...], ...],
    successors: tuple[tuple[tuple[int, ...], ...], ...],
    checker: Path,
) -> CheckedPathCount:
    """Count paths and identify the source-reachable certificate graph."""
    if not admitted or any(not layer for layer in admitted):
        raise ValueError("Nonempty ordered layers are required")
    if any(type(v) is not bool for layer in admitted for v in layer):
        raise ValueError("Node admission must be Boolean")
    if len(successors) != len(admitted) - 1:
        raise ValueError("Transition layers differ")
    for k, layer_edges in enumerate(successors):
        if len(layer_edges) != len(admitted[k]):
            raise ValueError("Transition source axis differs")
        for children in layer_edges:
            if len(set(children)) != len(children) or any(
                type(j) is not int or j < 0 or j >= len(admitted[k + 1])
                for j in children
            ):
                raise ValueError("Transition destination axis differs")
    nodes = [
        (k, i)
        for k, layer in enumerate(admitted)
        for i, included in enumerate(layer)
        if included
    ]
    indices = {node: index for index, node in enumerate(nodes)}
    adjacency: list[list[int]] = [[] for _ in nodes]
    for k, layer in enumerate(successors):
        for i, children in enumerate(layer):
            if (k, i) in indices:
                adjacency[indices[k, i]] = [
                    indices[k + 1, j] for j in children if (k + 1, j) in indices
                ]
    starts = [indices[0, i] for i, included in enumerate(admitted[0]) if included]
    finals = [
        indices[len(admitted) - 1, i]
        for i, included in enumerate(admitted[-1])
        if included
    ]
    final_set = set(finals)
    table = [[int(i in final_set) for i in range(len(nodes))]]
    for _ in range(len(admitted) - 1):
        table.append(
            [sum(table[-1][child] for child in children) for children in adjacency]
        )
    total = sum(table[-1][node] for node in starts)
    request = {
        "adjacency": adjacency,
        "starts": starts,
        "finals": finals,
        "table": table,
        "depth": len(admitted) - 1,
        "total": total,
        "set_graph": True,
    }
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (response.returncode, response.stdout) != (0, b"set-graph-accepted\n"):
        raise ValueError("Formal chronology path-count checker refused")
    return CheckedPathCount(total, reachable_identity(nodes, adjacency, starts, finals))
