"""Exact zero-dimensional lower-star persistence for a finite graph."""

from dataclasses import dataclass
from fractions import Fraction

Q = Fraction


@dataclass(frozen=True)
class Diagram:
    """Positive-lifetime finite pairs and essential component births."""

    finite: tuple[tuple[Q, Q], ...]
    essential: tuple[Q, ...]


def lower_star(values: tuple[Q, ...], edges: tuple[tuple[int, int], ...]) -> Diagram:
    """Compute H0 with vertex-first ties and index-ordered elder components."""
    if (
        not isinstance(values, tuple)
        or not values
        or any(type(value) is not Q for value in values)
        or not isinstance(edges, tuple)
    ):
        raise ValueError("a retained nonempty exact field and edge list are required")
    if any(
        not isinstance(edge, tuple)
        or len(edge) != 2
        or any(type(index) is not int for index in edge)
        or not 0 <= edge[0] < edge[1] < len(values)
        for edge in edges
    ) or len(set(edges)) != len(edges):
        raise ValueError("edges must be distinct ordered pairs of different vertices")
    parents = list(range(len(values)))
    births = list(values)

    def find(index: int) -> int:
        while parents[index] != index:
            index = parents[index]
        return index

    finite: list[tuple[Q, Q]] = []
    for a, b in sorted(
        edges, key=lambda edge: (max(values[edge[0]], values[edge[1]]), edge)
    ):
        left, right = find(a), find(b)
        if left == right:
            continue
        elder, younger = sorted((left, right), key=lambda index: (births[index], index))
        death = max(values[a], values[b])
        if births[younger] < death:
            finite.append((births[younger], death))
        parents[younger] = elder
    essential = tuple(
        sorted(births[index] for index in range(len(values)) if find(index) == index)
    )
    return Diagram(tuple(sorted(finite)), essential)


def components_at(
    values: tuple[Q, ...], edges: tuple[tuple[int, int], ...], threshold: Q
) -> int:
    """Count lower-star components at an inclusive exact threshold."""
    if type(threshold) is not Q:
        raise ValueError("an exact threshold is required")
    # Reuse validation for the complete graph, including inactive vertices.
    lower_star(values, edges)
    active = [index for index, value in enumerate(values) if value <= threshold]
    active_set = set(active)
    admitted = tuple((a, b) for a, b in edges if a in active_set and b in active_set)
    # A forest component is born at each vertex and lost at each successful merge.
    local = {old: index for index, old in enumerate(active)}
    if not active:
        return 0
    diagram = lower_star(
        tuple(values[index] for index in active),
        tuple((local[a], local[b]) for a, b in admitted),
    )
    return len(diagram.essential)
