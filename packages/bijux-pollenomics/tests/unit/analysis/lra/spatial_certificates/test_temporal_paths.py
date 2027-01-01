"""Check route nonidentifiability, costs and admissibility."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.temporal_paths import (
    Edge,
    optimal_paths,
)


def test_two_feasible_histories_depend_on_explicit_penalties() -> None:
    edges = (
        Edge("A", "B", F(1), 1, F(1), F(4)),
        Edge("B", "D", F(1), 1, F(0), F(0)),
        Edge("A", "C", F(1), 1, F(4), F(1)),
        Edge("C", "D", F(1), 1, F(0), F(0)),
    )
    assert optimal_paths(edges, "A", "D", F(1), 2, F(1), F(0)) == (
        F(1),
        (("A", "B", "D"),),
    )
    assert optimal_paths(edges, "A", "D", F(1), 2, F(0), F(1)) == (
        F(1),
        (("A", "C", "D"),),
    )
    assert optimal_paths(edges, "A", "D", F(1), 2, F(1), F(1))[1] == (
        ("A", "B", "D"),
        ("A", "C", "D"),
    )
    with pytest.raises(ValueError, match="No route"):
        optimal_paths(edges, "A", "D", F(1), 1, F(1), F(0))
    with pytest.raises(ValueError, match="No route"):
        optimal_paths(edges, "A", "D", F(2), 2, F(1), F(0))


def test_total_dead_end_expansions_are_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    from bijux_pollenomics.analysis.lra.spatial_certificates import temporal_paths

    monkeypatch.setattr(temporal_paths, "MAX_PATH_EXPANSIONS", 3)
    edges = tuple(Edge(str(i), str(i + 1), F(1), 1, F(0), F(0)) for i in range(5))
    with pytest.raises(ValueError, match="exceeds the supported bound"):
        optimal_paths(edges, "0", "unreachable", F(1), 6, F(1), F(0))
