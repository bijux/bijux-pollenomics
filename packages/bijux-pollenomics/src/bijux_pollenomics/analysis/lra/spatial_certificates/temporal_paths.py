"""Finite time-bounded paths for one conserved unit of synthetic cover."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

MAX_PATH_EXPANSIONS = 100_000


@dataclass(frozen=True)
class Edge:
    """A directed move with capacity, positive duration and two costs."""

    source: str
    target: str
    capacity: Fraction
    duration: int
    travel: Fraction
    disturbance: Fraction


def optimal_paths(
    edges: tuple[Edge, ...],
    start: str,
    end: str,
    demand: Fraction,
    deadline: int,
    travel_weight: Fraction,
    disturbance_weight: Fraction,
) -> tuple[Fraction, tuple[tuple[str, ...], ...]]:
    """Enumerate all admissible time-bounded single-path allocations."""
    if (
        not start
        or not end
        or start == end
        or not isinstance(deadline, int)
        or isinstance(deadline, bool)
        or not 1 <= deadline <= 16
    ):
        raise ValueError("Distinct endpoints and a deadline in [1,16] are required")
    if (
        any(
            not isinstance(v, Fraction) or v < 0
            for v in (demand, travel_weight, disturbance_weight)
        )
        or demand == 0
    ):
        raise ValueError(
            "Positive demand and nonnegative exact penalty weights are required"
        )
    if not edges or len({(e.source, e.target) for e in edges}) != len(edges):
        raise ValueError(
            "A finite edge set with unique directed identities is required"
        )
    if any(
        not e.source
        or not e.target
        or e.source == e.target
        or not isinstance(e.duration, int)
        or isinstance(e.duration, bool)
        or e.duration <= 0
        or any(
            not isinstance(v, Fraction) or v < 0
            for v in (e.capacity, e.travel, e.disturbance)
        )
        for e in edges
    ):
        raise ValueError(
            "Edges require positive duration and nonnegative exact capacity and costs"
        )
    outgoing = {
        node: tuple(e for e in edges if e.source == node)
        for node in {e.source for e in edges}
    }
    pending: list[tuple[str, int, Fraction, tuple[str, ...]]] = [
        (start, 0, Fraction(), (start,))
    ]
    feasible: list[tuple[Fraction, tuple[str, ...]]] = []
    expanded = 0
    while pending:
        expanded += 1
        if expanded > MAX_PATH_EXPANSIONS:
            raise ValueError("Finite path enumeration exceeds the supported bound")
        node, elapsed, cost, route = pending.pop()
        if node == end:
            feasible.append((cost, route))
            continue
        for edge in outgoing.get(node, ()):
            new_time = elapsed + edge.duration
            if edge.capacity >= demand and new_time <= deadline:
                pending.append(
                    (
                        edge.target,
                        new_time,
                        cost
                        + demand
                        * (
                            travel_weight * edge.travel
                            + disturbance_weight * edge.disturbance
                        ),
                        (*route, edge.target),
                    )
                )
        if len(pending) + len(feasible) > MAX_PATH_EXPANSIONS:
            raise ValueError("Finite path enumeration exceeds the supported bound")
    if not feasible:
        raise ValueError("No route satisfies the capacity and deadline")
    value = min(cost for cost, _ in feasible)
    return value, tuple(sorted(route for cost, route in feasible if cost == value))
