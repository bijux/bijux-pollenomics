"""Compare graph participation counts with complete small-path enumeration."""

from fractions import Fraction

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_allocations import (
    joint_block_graph,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_participation import (
    membership_participation,
)

from .test_joint_prediction_sensitivity import BINS
from .test_prediction_sensitivity import sample


def test_participation_matches_exhaustive_paths_and_tied_extrema() -> None:
    rows = [sample(str(i), str(i), "0", "2", (1, 1)) for i in range(4)]
    graph = joint_block_graph(rows, BINS, core_id="core")
    paths = list(graph)
    assert len(paths) > 2
    costs = tuple(
        tuple(Fraction(block.stop - block.start) for block in layer)
        for layer in graph.layers
    )
    scored = [
        (path, sum((costs[k][i] for k, i in enumerate(path)), Fraction()))
        for path in paths
    ]
    for optimum in (None, "minimum", "maximum"):
        if optimum is None:
            selected = paths
            result = membership_participation(graph)
        else:
            best = (min if optimum == "minimum" else max)(value for _, value in scored)
            selected = [path for path, value in scored if value == best]
            result = membership_participation(graph, costs=costs, optimum=optimum)
        assert selected
        for item in result:
            layer = next(
                k for k, bin_ in enumerate(graph.bins) if bin_.bin_id == item.bin_id
            )
            count = sum(
                item.sample_id
                in graph.layers[layer][path[layer]].selection.selected_sample_ids
                for path in selected
            )
            assert (item.paths_containing, item.total_paths) == (count, len(selected))
            assert item.disposition == (
                "absent"
                if count == 0
                else "necessary"
                if count == len(selected)
                else "optional"
            )


def test_participation_rejects_unpaired_or_empty_scores() -> None:
    rows = [sample(str(i), str(i), "0", "2", (1, 1)) for i in range(2)]
    graph = joint_block_graph(rows, BINS, core_id="core")
    with pytest.raises(ValueError, match="together"):
        membership_participation(graph, optimum="minimum")
    costs = tuple(tuple(None for _ in layer) for layer in graph.layers)
    with pytest.raises(ValueError, match="No complete"):
        membership_participation(graph, costs=costs, optimum="minimum")


def test_excluded_nodes_are_absent_and_tied_optima_remain_distinct() -> None:
    rows = [sample(str(i), str(i), "0", "2", (1, 1)) for i in range(4)]
    graph = joint_block_graph(rows, BINS, core_id="core")
    costs = tuple(
        tuple(None if k == 0 and i == 0 else Fraction() for i, _ in enumerate(layer))
        for k, layer in enumerate(graph.layers)
    )
    paths = [path for path in graph if costs[0][path[0]] is not None]
    assert len(paths) > 1
    for optimum in ("minimum", "maximum"):
        result = membership_participation(graph, costs=costs, optimum=optimum)
        for item in result:
            layer = next(
                k for k, bin_ in enumerate(graph.bins) if bin_.bin_id == item.bin_id
            )
            expected = sum(
                item.sample_id
                in graph.layers[layer][path[layer]].selection.selected_sample_ids
                for path in paths
            )
            assert (item.paths_containing, item.total_paths) == (expected, len(paths))
