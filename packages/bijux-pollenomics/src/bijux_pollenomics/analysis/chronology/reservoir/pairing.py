"""Exact finite nonlinear calibration and material-offset controls."""

from collections import deque
from fractions import Fraction


def feasible_ages(
    ages: tuple[Fraction, ...],
    offsets: tuple[Fraction, ...],
    observation: Fraction,
    error: Fraction,
) -> tuple[tuple[Fraction, Fraction], ...]:
    """Enumerate declared nonnegative calendar ages and offsets for C(t)=t²."""
    if (
        not ages
        or not offsets
        or any(type(x) is not Fraction or x < 0 for x in (*ages, *offsets))
        or type(observation) is not Fraction
        or type(error) is not Fraction
        or error < 0
    ):
        raise ValueError("nonnegative exact support and error are required")
    return tuple(
        (t, r) for t in ages for r in offsets if abs(t * t + r - observation) <= error
    )


def difference_variance(a: Fraction, b: Fraction, covariance: Fraction) -> Fraction:
    """Variance of a paired error difference for a valid two-error covariance."""
    if (
        any(type(x) is not Fraction for x in (a, b, covariance))
        or a < 0
        or b < 0
        or covariance * covariance > a * b
    ):
        raise ValueError("positive-semidefinite exact covariance is required")
    return a + b - 2 * covariance


def relative_offset(
    edges: tuple[tuple[str, str, Fraction], ...], source: str, target: str
) -> Fraction | None:
    """Recover target−source offset from exact contemporaneous pair differences.

    Each edge (a,b,d) states offset[b]−offset[a]=d. Inconsistent cycles are
    model conflict. A disconnected target is unavailable, not an offset of zero.
    """
    if (
        not isinstance(source, str)
        or not source.strip()
        or source != source.strip()
        or not isinstance(target, str)
        or not target.strip()
        or target != target.strip()
    ):
        raise ValueError("canonical material names required")
    graph: dict[str, list[tuple[str, Fraction]]] = {source: [], target: []}
    for edge in edges:
        if (
            not isinstance(edge, tuple)
            or len(edge) != 3
            or any(
                not isinstance(x, str) or not x.strip() or x != x.strip()
                for x in edge[:2]
            )
            or edge[0] == edge[1]
            or type(edge[2]) is not Fraction
        ):
            raise ValueError("distinct materials and exact differences required")
        a, b, d = edge
        graph.setdefault(a, []).append((b, d))
        graph.setdefault(b, []).append((a, -d))
    values: dict[str, Fraction] = {}
    for node in graph:
        if node in values:
            continue
        values[node] = Fraction()
        queue = deque([node])
        while queue:
            current = queue.popleft()
            for nxt, d in graph[current]:
                proposed = values[current] + d
                if nxt in values:
                    if values[nxt] != proposed:
                        raise ValueError("conflicting offset cycle")
                else:
                    values[nxt] = proposed
                    queue.append(nxt)
    # Re-traverse from source to determine connection independently of gauges.
    reachable = {source}
    queue = deque([source])
    while queue:
        for nxt, _ in graph[queue.popleft()]:
            if nxt not in reachable:
                reachable.add(nxt)
                queue.append(nxt)
    return values[target] - values[source] if target in reachable else None
