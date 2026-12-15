"""Conditional score certificates for finite layered chronology graphs."""

from dataclasses import dataclass
from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import Literal

from .chronology_graph_identity import GraphIdentity, reachable_identity


@dataclass(frozen=True, slots=True)
class CertifiedScoreBounds:
    """Exact bounds and attaining layer-local paths on the represented graph."""

    minimum: Fraction
    maximum: Fraction
    lower_path: tuple[int, ...]
    upper_path: tuple[int, ...]
    path_count: int
    path_count_certified: bool = False
    trace_certified: bool = False
    graph: GraphIdentity | None = None
    strict_order: Literal["left-strict", "right-strict", "indeterminate"] | None = None


def certified_layered_bounds(
    layers: tuple[tuple[Fraction | None, ...], ...],
    successors: tuple[tuple[tuple[int, ...], ...], ...],
    checker: Path,
    *,
    ranking_checker: Path | None = None,
    trace_checker: Path | None = None,
) -> CertifiedScoreBounds:
    """Certify additive extrema; None excludes a node from scored paths.

    The checker proves bounds and witness paths for the supplied finite graph.
    Construction, source identity, score arithmetic and the path count remain
    obligations of the caller and are not certified by the Lean theorem.
    """
    if not layers or any(not layer for layer in layers):
        raise ValueError("Nonempty ordered layers are required")
    if len(successors) != len(layers) - 1:
        raise ValueError("Transition layers differ")
    for k, adjacency in enumerate(successors):
        if len(adjacency) != len(layers[k]):
            raise ValueError("Transition source axis differs")
        for destinations in adjacency:
            if len(set(destinations)) != len(destinations) or any(
                type(j) is not int or j < 0 or j >= len(layers[k + 1])
                for j in destinations
            ):
                raise ValueError("Transition destination axis differs")
    if any(
        value is not None and not isinstance(value, Fraction)
        for layer in layers
        for value in layer
    ):
        raise ValueError("Scores must be exact fractions")

    # Only source-reachable scored nodes can occur in a complete scored path.
    reachable = [{i for i, value in enumerate(layers[0]) if value is not None}]
    for k, adjacency in enumerate(successors):
        reachable.append(
            {
                j
                for i in reachable[-1]
                for j in adjacency[i]
                if layers[k + 1][j] is not None
            }
        )
    if not reachable[-1]:
        raise ValueError("No complete scored chronology")
    nodes = [(k, i) for k, indices in enumerate(reachable) for i in sorted(indices)]
    indices = {node: index for index, node in enumerate(nodes)}
    exact = [layers[k][i] for k, i in nodes]
    assert all(value is not None for value in exact)
    values = [value for value in exact if value is not None]
    scale = lcm(*(value.denominator for value in values))
    weights = [value.numerator * (scale // value.denominator) for value in values]
    low = [0] * len(nodes)
    high = [0] * len(nodes)
    counts = [0] * len(nodes)
    ranks = [layer for layer, _ in nodes]
    lower_parents = [0] * len(nodes)
    upper_parents = [0] * len(nodes)
    low_paths: list[tuple[int, ...]] = [()] * len(nodes)
    high_paths: list[tuple[int, ...]] = [()] * len(nodes)
    starts = [indices[0, i] for i in sorted(reachable[0])]
    for node in starts:
        low[node] = high[node] = weights[node]
        counts[node] = 1
        low_paths[node] = high_paths[node] = (node,)
    edges: list[list[int]] = []
    for k, adjacency in enumerate(successors):
        for i in sorted(reachable[k]):
            source = indices[k, i]
            for j in adjacency[i]:
                if j not in reachable[k + 1]:
                    continue
                target = indices[k + 1, j]
                edges.append([source, target])
                lower = low[source] + weights[target]
                upper = high[source] + weights[target]
                if counts[target] == 0 or lower < low[target]:
                    low[target], low_paths[target] = lower, (*low_paths[source], target)
                    lower_parents[target] = source
                if counts[target] == 0 or upper > high[target]:
                    high[target], high_paths[target] = (
                        upper,
                        (*high_paths[source], target),
                    )
                    upper_parents[target] = source
                counts[target] += counts[source]
    finals = [indices[len(layers) - 1, i] for i in sorted(reachable[-1])]
    least = min(finals, key=low.__getitem__)
    greatest = max(finals, key=high.__getitem__)
    request = {
        "certificate": {
            "weights": weights,
            "lower": low,
            "upper": high,
            "starts": starts,
            "finals": finals,
            "edges": edges,
            "minimum": low[least],
            "maximum": high[greatest],
        },
        "lowerPath": low_paths[least],
        "upperPath": high_paths[greatest],
    }
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (response.returncode, response.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal chronology-score checker refused")
    trace_certified = False
    if trace_checker is not None:
        trace_request = {
            "graph": request["certificate"],
            "ranks": ranks,
            "lowerParents": lower_parents,
            "upperParents": upper_parents,
        }
        trace = subprocess.run(
            [str(trace_checker)],
            input=json.dumps(trace_request).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        if (trace.returncode, trace.stdout) != (0, b"trace-accepted\n"):
            raise ValueError("Formal chronology trace checker refused")
        trace_certified = True
    strict_order: Literal["left-strict", "right-strict", "indeterminate"] | None = None
    if ranking_checker is not None:
        if high[greatest] < 0:
            strict_order = "left-strict"
        elif low[least] > 0:
            strict_order = "right-strict"
        else:
            strict_order = "indeterminate"
        ranking = subprocess.run(
            [str(ranking_checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        if (ranking.returncode, ranking.stdout) != (0, (strict_order + "\n").encode()):
            raise ValueError("Formal chronology ranking checker refused")
    certificate_adjacency: list[list[int]] = [[] for _ in nodes]
    for source, target in edges:
        certificate_adjacency[source].append(target)
    identity = reachable_identity(nodes, certificate_adjacency, starts, finals)
    return CertifiedScoreBounds(
        Fraction(low[least], scale),
        Fraction(high[greatest], scale),
        tuple(nodes[node][1] for node in low_paths[least]),
        tuple(nodes[node][1] for node in high_paths[greatest]),
        sum(counts[node] for node in finals),
        strict_order=strict_order,
        trace_certified=trace_certified,
        graph=identity,
    )
