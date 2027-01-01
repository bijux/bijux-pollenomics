"""Exhaustive finite simple-path adoption histories under stated delays."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class Edge:
    """A directed traversal with a named edge and exact nonnegative cost."""

    name: str
    start: str
    end: str
    cost: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                not isinstance(x, str) or not x or x != x.strip()
                for x in (self.name, self.start, self.end)
            )
            or self.start == self.end
            or type(self.cost) is not Fraction
            or self.cost < 0
        ):
            raise ValueError(
                "canonical directed edges and nonnegative exact cost required"
            )


@dataclass(frozen=True)
class History:
    """One modeled path, its seed, arrival times and chosen edge sequence."""

    seed: str
    edges: tuple[str, ...]
    arrivals: tuple[tuple[str, Fraction], ...]


def histories(
    edges: tuple[Edge, ...],
    seeds: tuple[str, ...],
    target: str,
    observations: dict[str, tuple[Fraction, Fraction]],
    delays: dict[str, tuple[Fraction, Fraction]],
    mode: Literal["all", "shortest"],
) -> tuple[History, ...]:
    """Enumerate simple seed-to-target paths and retain jointly feasible data.

    Each seed has modeled adoption time zero. A node's detection time may be
    any value in its declared nonnegative delay interval after arrival. Every
    observed node must occur on a path; unobserved nodes add no constraint.
    """
    if (
        not edges
        or any(not isinstance(e, Edge) for e in edges)
        or len({e.name for e in edges}) != len(edges)
    ):
        raise ValueError("a nonempty uniquely identified edge family is required")
    nodes = {node for e in edges for node in (e.start, e.end)}
    if (
        not seeds
        or any(not isinstance(s, str) for s in seeds)
        or len(set(seeds)) != len(seeds)
        or any(s not in nodes for s in seeds)
        or not isinstance(target, str)
        or target not in nodes
        or mode not in ("all", "shortest")
    ):
        raise ValueError("valid seeds, target and path mode are required")
    if set(observations) != set(delays) or not set(observations).issubset(nodes):
        raise ValueError("each observed node requires a declared delay")
    for node, pair in observations.items():
        delay = delays[node]
        if (
            not isinstance(pair, tuple)
            or not isinstance(delay, tuple)
            or len(pair) != 2
            or len(delay) != 2
            or any(type(x) is not Fraction for x in (*pair, *delay))
            or pair[0] > pair[1]
            or delay[0] < 0
            or delay[0] > delay[1]
        ):
            raise ValueError(
                "ordered exact observations and nonnegative delays are required"
            )
    candidates: list[History] = []

    def walk(
        seed: str,
        node: str,
        elapsed: Fraction,
        path: tuple[str, ...],
        times: tuple[tuple[str, Fraction], ...],
    ) -> None:
        if node == target:
            candidates.append(History(seed, path, times))
            return
        visited = {entry[0] for entry in times}
        for edge in edges:
            if edge.start == node and edge.end not in visited:
                walk(
                    seed,
                    edge.end,
                    elapsed + edge.cost,
                    (*path, edge.name),
                    (*times, (edge.end, elapsed + edge.cost)),
                )

    for seed in seeds:
        walk(seed, seed, Fraction(0), (), ((seed, Fraction(0)),))
    if mode == "shortest" and candidates:
        shortest = {
            seed: min(p.arrivals[-1][1] for p in candidates if p.seed == seed)
            for seed in seeds
            if any(p.seed == seed for p in candidates)
        }
        candidates = [
            path for path in candidates if path.arrivals[-1][1] == shortest[path.seed]
        ]
    result = []
    for path in candidates:
        arrivals = dict(path.arrivals)
        if not set(observations).issubset(arrivals):
            continue
        if all(
            max(observations[node][0], arrivals[node] + delays[node][0])
            <= min(observations[node][1], arrivals[node] + delays[node][1])
            for node in observations
        ):
            result.append(path)
    return tuple(result)


def common_edge(
    paths: tuple[History, ...], edge: str
) -> tuple[Literal["universal", "avoidable", "infeasible"], History | None]:
    """Return a universal result, avoiding path, or explicit empty-family status."""
    if (
        not isinstance(edge, str)
        or not edge
        or any(not isinstance(path, History) for path in paths)
    ):
        raise ValueError("a named edge and valid histories are required")
    if not paths:
        return "infeasible", None
    for path in paths:
        if edge not in path.edges:
            return "avoidable", path
    return "universal", None
