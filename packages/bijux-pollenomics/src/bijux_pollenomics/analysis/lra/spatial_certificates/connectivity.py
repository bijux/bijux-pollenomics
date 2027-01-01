"""Exact connected-event probability under a finite joint field law."""

from __future__ import annotations

from fractions import Fraction


def connection_probability(
    adjacency: tuple[tuple[int, ...], ...],
    states: tuple[tuple[Fraction, tuple[Fraction, ...]], ...],
    start: frozenset[int],
    end: frozenset[int],
    threshold: Fraction = Fraction(0),
) -> Fraction:
    """Sum probabilities of fields whose strictly positive cells join regions."""
    n = len(adjacency)
    if (
        not n
        or not start
        or not end
        or any(isinstance(i, bool) or not isinstance(i, int) for i in (*start, *end))
        or not start <= set(range(n))
        or not end <= set(range(n))
    ):
        raise ValueError("A nonempty graph and valid nonempty regions are required")
    if not isinstance(threshold, Fraction):
        raise ValueError("Threshold must be an exact fraction")
    for i, neighbors in enumerate(adjacency):
        if len(set(neighbors)) != len(neighbors) or any(
            isinstance(j, bool)
            or not isinstance(j, int)
            or not 0 <= j < n
            or j == i
            or i not in adjacency[j]
            for j in neighbors
        ):
            raise ValueError("Adjacency must be a simple symmetric graph")
    if (
        not states
        or any(
            not isinstance(p, Fraction)
            or p < 0
            or len(values) != n
            or any(not isinstance(v, Fraction) for v in values)
            for p, values in states
        )
        or sum(p for p, _ in states) != 1
    ):
        raise ValueError(
            "A nonempty exact probability law on complete field states is required"
        )
    total = Fraction()
    for probability, values in states:
        active = {i for i, value in enumerate(values) if value > threshold}
        seen = set(start) & active
        frontier = list(seen)
        while frontier:
            i = frontier.pop()
            for j in adjacency[i]:
                if j in active and j not in seen:
                    seen.add(j)
                    frontier.append(j)
        if seen & end:
            total += probability
    return total
