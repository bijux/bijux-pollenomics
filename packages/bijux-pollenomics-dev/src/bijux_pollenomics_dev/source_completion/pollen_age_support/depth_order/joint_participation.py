"""Count sample-bin participation in represented joint chronology paths."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .joint_allocations import JointBlockGraph


@dataclass(frozen=True, slots=True)
class MembershipParticipation:
    """Path counts for one sample-bin membership, including zero occurrences."""

    bin_id: str
    sample_id: str
    paths_containing: int
    total_paths: int

    @property
    def disposition(self) -> Literal["absent", "optional", "necessary"]:
        """Classify membership relative to the represented path population."""
        if self.paths_containing == 0:
            return "absent"
        if self.paths_containing == self.total_paths:
            return "necessary"
        return "optional"


def membership_participation(
    graph: JointBlockGraph,
    *,
    costs: tuple[tuple[Fraction | None, ...], ...] | None = None,
    optimum: Literal["minimum", "maximum"] | None = None,
) -> tuple[MembershipParticipation, ...]:
    """Count represented complete paths containing each native sample in each bin.

    With costs, only scored nodes and paths attaining the specified exact
    additive extremum are counted. Counts concern graph paths, not probabilities.
    Source identity and the graph's physical completeness remain caller duties.
    """
    if (costs is None) != (optimum is None):
        raise ValueError("Exact costs and an extremum must be supplied together")
    if optimum not in (None, "minimum", "maximum"):
        raise ValueError("Unknown chronology extremum")
    if costs is None:
        costs = tuple(tuple(Fraction() for _ in layer) for layer in graph.layers)
    if (
        len(costs) != len(graph.layers)
        or any(
            len(row) != len(layer)
            for row, layer in zip(costs, graph.layers, strict=True)
        )
        or any(
            value is not None and not isinstance(value, Fraction)
            for row in costs
            for value in row
        )
    ):
        raise ValueError("Chronology score axis differs")
    if not graph.layers or any(not layer for layer in graph.layers):
        raise ValueError("No complete chronology path")
    sign = -1 if optimum == "maximum" else 1
    normalized = tuple(
        tuple(None if v is None else v * sign for v in row) for row in costs
    )
    # Each state retains all-path counts as well as its optimal score and ties.
    forward: list[list[tuple[int, Fraction | None, int]]] = [
        [(1, v, 1) if v is not None else (0, None, 0) for v in normalized[0]]
    ]
    for k, edges in enumerate(graph.successors):
        row: list[tuple[int, Fraction | None, int]] = [
            (0, None, 0) for _ in normalized[k + 1]
        ]
        for i, destinations in enumerate(edges):
            count, best, ways = forward[k][i]
            if best is None:
                continue
            for j in destinations:
                value = normalized[k + 1][j]
                if value is None:
                    continue
                old_count, old_best, old_ways = row[j]
                candidate = best + value
                row[j] = (
                    old_count + count,
                    candidate if old_best is None or candidate < old_best else old_best,
                    ways
                    if old_best is None or candidate < old_best
                    else old_ways + ways
                    if candidate == old_best
                    else old_ways,
                )
        forward.append(row)
    backward: list[list[tuple[int, Fraction | None, int]]] = [[] for _ in normalized]
    backward[-1] = [
        (1, v, 1) if v is not None else (0, None, 0) for v in normalized[-1]
    ]
    for k in range(len(normalized) - 2, -1, -1):
        row = []
        for i, destinations in enumerate(graph.successors[k]):
            value = normalized[k][i]
            candidates = [
                backward[k + 1][j]
                for j in destinations
                if backward[k + 1][j][1] is not None
            ]
            if value is None or not candidates:
                row.append((0, None, 0))
                continue
            best = min(item[1] for item in candidates if item[1] is not None)
            row.append(
                (
                    sum(item[0] for item in candidates),
                    value + best,
                    sum(item[2] for item in candidates if item[1] == best),
                )
            )
        backward[k] = row
    available = [entry[1] for entry in forward[-1] if entry[1] is not None]
    if not available:
        raise ValueError("No complete chronology path")
    best = min(available)
    total = (
        sum(entry[0] for entry in forward[-1])
        if optimum is None
        else sum(entry[2] for entry in forward[-1] if entry[1] == best)
    )
    sample_ids = sorted(
        row.sample.sample_id for group in graph._groups for row in group
    )
    result: list[MembershipParticipation] = []
    for k, (bin_, layer) in enumerate(zip(graph.bins, graph.layers, strict=True)):
        memberships = {sample_id: 0 for sample_id in sample_ids}
        for i, block in enumerate(layer):
            left_count, left_best, left_ways = forward[k][i]
            right_count, right_best, right_ways = backward[k][i]
            value = normalized[k][i]
            if left_best is None or right_best is None or value is None:
                continue
            count = (
                left_count * right_count
                if optimum is None
                else (
                    left_ways * right_ways
                    if left_best + right_best - value == best
                    else 0
                )
            )
            for sample_id in block.selection.selected_sample_ids:
                memberships[sample_id] += count
        result.extend(
            MembershipParticipation(bin_.bin_id, sample_id, count, total)
            for sample_id, count in memberships.items()
        )
    return tuple(result)
