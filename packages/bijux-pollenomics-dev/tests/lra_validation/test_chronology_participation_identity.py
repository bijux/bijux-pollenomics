"""Bind chronology participation to its represented graph and score population."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.abborrtjarne_participation import (
    account,
    participation_input_identity,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.extrema import (
    DepthCountSample,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_allocations import (
    JointBlockGraph,
    joint_block_graph,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_participation import (
    extremal_membership_participation,
    membership_participation,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.joint_membership import (
    AgeBin,
    MarginalAgeCountSample,
)


def fixture() -> tuple[JointBlockGraph, list[list[Any]]]:
    rows = [
        DepthCountSample(
            MarginalAgeCountSample(str(i), Decimal(0), Decimal(2), 1, 2), Decimal(i)
        )
        for i in range(4)
    ]
    bins = (
        AgeBin("first", Decimal(0), Decimal(1)),
        AgeBin("second", Decimal(1), Decimal(2)),
    )
    graph = joint_block_graph(rows, bins, core_id="core")
    scores = [
        [(Fraction(i), Fraction(k + i, 2)) for i, _ in enumerate(layer)]
        for k, layer in enumerate(graph.layers)
    ]
    return graph, scores


def test_graph_membership_edges_and_exact_score_identities_change_independently() -> (
    None
):
    graph, scores = fixture()
    methods = ("a", "b")
    original = participation_input_identity(graph, scores, methods)
    assert participation_input_identity(graph, scores, methods) == original
    changed_scores = [list(row) for row in scores]
    changed_scores[0][0] = (
        changed_scores[0][0][0] + Fraction(1, 7),
        changed_scores[0][0][1],
    )
    changed = participation_input_identity(graph, changed_scores, methods)
    assert changed["graph_sha256"] == original["graph_sha256"]
    assert changed["scores_sha256"] != original["scores_sha256"]
    changed = participation_input_identity(graph, scores, tuple(reversed(methods)))
    assert changed["scores_sha256"] != original["scores_sha256"]
    block = graph.layers[0][0]
    selected = tuple(reversed(block.selection.selected_sample_ids)) + (
        graph.sample_ids[-1],
    )
    modified = replace(
        block, selection=replace(block.selection, selected_sample_ids=selected)
    )
    layers = ((modified, *graph.layers[0][1:]), *graph.layers[1:])
    changed = participation_input_identity(
        replace(graph, layers=layers), scores, methods
    )
    assert changed["graph_sha256"] != original["graph_sha256"]
    assert changed["scores_sha256"] != original["scores_sha256"]
    changed = participation_input_identity(
        replace(graph, feasible_path_count=graph.feasible_path_count + 1),
        scores,
        methods,
    )
    assert changed["graph_sha256"] != original["graph_sha256"]
    edges = list(graph.successors)
    first_layer = list(edges[0])
    first_layer[0] = (*first_layer[0], *first_layer[0][:1])
    edges[0] = tuple(first_layer)
    changed = participation_input_identity(
        replace(graph, successors=tuple(edges)), scores, methods
    )
    if first_layer[0]:
        assert changed["graph_sha256"] != original["graph_sha256"]


def test_unknown_or_duplicated_node_memberships_are_refused() -> None:
    graph, _ = fixture()
    block = graph.layers[0][0]
    sample = block.selection.selected_sample_ids[0]
    for selected in ((sample, sample), ("unregistered",)):
        replacement = replace(
            block, selection=replace(block.selection, selected_sample_ids=selected)
        )
        altered = replace(
            graph, layers=((replacement, *graph.layers[0][1:]), *graph.layers[1:])
        )
        with pytest.raises(ValueError, match="unique known samples"):
            membership_participation(altered)


def test_retained_source_account_has_stable_representation_identities() -> None:
    root = Path(__file__).resolve()
    while not (root / "configs/pytest.ini").is_file():
        root = root.parent
    first = account(root)
    second = account(root)
    assert first["schema_version"] == "abborrtjarne-chronology-participation.v1"
    assert first["input_identity"] == second["input_identity"]
    assert first["source_input_sha256"] == second["source_input_sha256"]
    assert len(first["source_input_sha256"]) == 4
    assert all(len(value) == 64 for value in first["input_identity"].values())
    assert first["feasible"] == second["feasible"]
    for comparison in first["paired_score_extrema"]:
        minimum = Fraction(**comparison["minimum_score"])
        maximum = Fraction(**comparison["maximum_score"])
        assert minimum <= maximum


@pytest.mark.parametrize(
    "mode",
    [
        "negative",
        "out_of_range",
        "boolean",
        "edge_layer",
        "edge_rows",
        "bin_axis",
        "duplicate_bins",
    ],
)
def test_malformed_graph_axes_refuse_before_counting(mode: str) -> None:
    graph, _ = fixture()
    if mode in {"negative", "out_of_range", "boolean"}:
        edges = list(graph.successors)
        rows = list(edges[0])
        destination = {
            "negative": -1,
            "out_of_range": len(graph.layers[1]),
            "boolean": True,
        }[mode]
        rows[0] = (destination,)
        edges[0] = tuple(rows)
        altered = replace(graph, successors=tuple(edges))
    elif mode == "edge_layer":
        altered = replace(graph, successors=())
    elif mode == "edge_rows":
        altered = replace(graph, successors=(graph.successors[0][1:],))
    elif mode == "bin_axis":
        altered = replace(graph, bins=graph.bins[:1])
    else:
        altered = replace(graph, bins=(graph.bins[0], graph.bins[0]))
    with pytest.raises(ValueError, match="graph axes or successor indices"):
        membership_participation(altered)


def test_parallel_edges_count_as_distinct_represented_paths() -> None:
    graph, _ = fixture()
    edges = list(graph.successors)
    rows = list(edges[0])
    index = next(i for i, destinations in enumerate(rows) if destinations)
    rows[index] = (*rows[index], rows[index][0])
    edges[0] = tuple(rows)
    altered = replace(graph, successors=tuple(edges))
    paths = list(altered)
    assert len(paths) > len(set(paths))
    result = membership_participation(altered)
    assert all(row.total_paths == len(paths) for row in result)
    for row in result:
        layer = next(
            i for i, bin_ in enumerate(altered.bins) if bin_.bin_id == row.bin_id
        )
        count = sum(
            row.sample_id
            in altered.layers[layer][path[layer]].selection.selected_sample_ids
            for path in paths
        )
        assert row.paths_containing == count


def test_structurally_unreachable_nodes_do_not_contribute_to_any_population() -> None:
    graph, scores = fixture()
    assert 0 not in {destination for row in graph.successors[0] for destination in row}
    paths = list(graph)
    assert paths and all(path[1] != 0 for path in paths)
    costs = tuple(tuple(cell[0] for cell in layer) for layer in scores)
    scored = [
        (path, sum((costs[k][index] for k, index in enumerate(path)), Fraction()))
        for path in paths
    ]
    for optimum in (None, "minimum", "maximum"):
        selected = (
            paths
            if optimum is None
            else [
                path
                for path, score in scored
                if score
                == (min if optimum == "minimum" else max)(value for _, value in scored)
            ]
        )
        result = (
            membership_participation(graph)
            if optimum is None
            else membership_participation(graph, costs=costs, optimum=optimum)
        )
        if optimum is not None:
            observed_score, observed_rows = extremal_membership_participation(
                graph, costs, optimum
            )
            expected_score = (min if optimum == "minimum" else max)(
                value for _, value in scored
            )
            assert observed_score == expected_score
            assert observed_rows == result
        for row in result:
            layer = next(
                i for i, bin_ in enumerate(graph.bins) if bin_.bin_id == row.bin_id
            )
            expected = sum(
                row.sample_id
                in graph.layers[layer][path[layer]].selection.selected_sample_ids
                for path in selected
            )
            assert (row.paths_containing, row.total_paths) == (expected, len(selected))


def test_disconnected_layers_have_no_complete_path() -> None:
    graph, _ = fixture()
    disconnected = replace(graph, successors=(tuple(() for _ in graph.layers[0]),))
    assert not list(disconnected)
    with pytest.raises(ValueError, match="No complete chronology path"):
        membership_participation(disconnected)


def test_hosted_route_includes_the_participation_sources_and_controls() -> None:
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve()
    while not (root / "configs/pytest.ini").is_file():
        root = root.parent
    document = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = document["on"]["pull_request"]["paths"]
    tests = (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/depth_order/test_joint_participation.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_abborrtjarne_participation.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_chronology_participation_identity.py",
    )
    consumed = (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_age_support/depth_order/joint_participation.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_age_support/depth_order/abborrtjarne_participation.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/conftest.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/depth_order/test_joint_prediction_sensitivity.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/depth_order/test_prediction_sensitivity.py",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-004.json",
        "docs/report/pollen-reconstruction/age-interval-sensitivity/age-bin-support.csv",
        "docs/report/pollen-reconstruction/age-interval-sensitivity/config.json",
        "docs/report/pollen-reconstruction/age-interval-sensitivity/predictions/site-13338.json",
    )
    for path in (*tests, *consumed):
        assert any(fnmatchcase(path, pattern) for pattern in paths), path
    commands = [
        step.get("run", "")
        for step in document["jobs"]["delivery-preflight-tests"]["steps"]
    ]
    assert all(any(test in command for command in commands) for test in tests)


def test_negative_and_tied_extrema_are_stated_with_their_correct_sign() -> None:
    graph, _ = fixture()
    costs = tuple(
        tuple(Fraction(-1 if k == 0 else -2, 3) for _ in layer)
        for k, layer in enumerate(graph.layers)
    )
    paths = list(graph)
    assert len(paths) > 1
    for optimum in ("minimum", "maximum"):
        score, rows = extremal_membership_participation(graph, costs, optimum)
        assert score == -1
        assert all(row.total_paths == len(paths) for row in rows)
