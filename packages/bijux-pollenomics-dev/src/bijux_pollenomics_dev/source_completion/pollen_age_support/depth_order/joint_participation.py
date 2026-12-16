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


def _membership_participation(
    graph: JointBlockGraph,
    *,
    costs: tuple[tuple[Fraction | None, ...], ...] | None = None,
    optimum: Literal["minimum", "maximum"] | None = None,
) -> tuple[tuple[MembershipParticipation, ...], Fraction | None]:
    """Count represented complete paths containing each native sample in each bin.

    With costs, only scored nodes and paths attaining the specified exact
    additive extremum are counted. Counts concern graph paths, not probabilities.
    Source identity and the graph's physical completeness remain caller duties.
    """
    if not graph.layers or any(not layer for layer in graph.layers):
        raise ValueError("No complete chronology path")
    if (
        len(graph.bins) != len(graph.layers)
        or len({bin_.bin_id for bin_ in graph.bins}) != len(graph.bins)
        or len(graph.successors) != len(graph.layers) - 1
        or any(
            len(edges) != len(graph.layers[k])
            or any(
                type(destination) is not int
                or not 0 <= destination < len(graph.layers[k + 1])
                for destinations in edges
                for destination in destinations
            )
            for k, edges in enumerate(graph.successors)
        )
    ):
        raise ValueError("Chronology graph axes or successor indices differ")
    sample_ids = graph.sample_ids
    if len(sample_ids) != len(set(sample_ids)):
        raise ValueError("Chronology sample roster must be unique")
    known_samples = set(sample_ids)
    for layer in graph.layers:
        for block in layer:
            selected = block.selection.selected_sample_ids
            if (
                len(selected) != len(set(selected))
                or not set(selected) <= known_samples
            ):
                raise ValueError(
                    "Chronology node membership must contain unique known samples"
                )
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
    sorted_sample_ids = sorted(sample_ids)
    result: list[MembershipParticipation] = []
    for k, (bin_, layer) in enumerate(zip(graph.bins, graph.layers, strict=True)):
        memberships = dict.fromkeys(sorted_sample_ids, 0)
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
    return tuple(result), (best * sign if optimum is not None else None)


def membership_participation(
    graph: JointBlockGraph,
    *,
    costs: tuple[tuple[Fraction | None, ...], ...] | None = None,
    optimum: Literal["minimum", "maximum"] | None = None,
) -> tuple[MembershipParticipation, ...]:
    """Return represented path-membership counts for all or exact-optimal paths."""
    return _membership_participation(graph, costs=costs, optimum=optimum)[0]


def extremal_membership_participation(
    graph: JointBlockGraph,
    costs: tuple[tuple[Fraction | None, ...], ...],
    optimum: Literal["minimum", "maximum"],
) -> tuple[Fraction, tuple[MembershipParticipation, ...]]:
    """Return the exact attained score and membership counts from one traversal."""
    rows, score = _membership_participation(graph, costs=costs, optimum=optimum)
    if score is None:
        raise ValueError("Exact costs and an extremum are required")
    return score, rows
