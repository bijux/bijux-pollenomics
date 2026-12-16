"""Check path-count certificates against exhaustive and retained graphs."""

from itertools import product
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.lra_validation.chronology_path_count import (
    checked_path_count,
)

ROOT = Path(__file__).resolve().parents[4]


def checker(selected: str | None) -> Path:
    if selected is None:
        pytest.skip("Compiled chronology path-count checker was not selected")
    return Path(selected)


def test_path_count_matches_exhaustive_graphs() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER"))
    admitted = ((True, True, False), (True, True, True), (True, True))
    edges = (((0, 1), (0, 1), (2,)), ((0,), (1,), (0,)))
    paths = [
        (i, j, k)
        for i, j, k in product(range(3), range(3), range(2))
        if admitted[0][i] and j in edges[0][i] and k in edges[1][j]
    ]
    assert checked_path_count(admitted, edges, binary) == len(paths) == 4
    assert checked_path_count(((True,), (False,)), (((0,),),), binary) == 0
    assert checked_path_count(((True, True, False),), (), binary) == 2
    with pytest.raises(ValueError, match="destination"):
        checked_path_count(admitted, (((0, 0), (0,), ()), edges[1]), binary)


def test_set_graph_mode_refuses_ambiguous_list_certificates() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER"))
    good = {
        "adjacency": [[]],
        "finals": [0],
        "starts": [0],
        "table": [[1]],
        "depth": 0,
        "total": 1,
    }
    cases = [
        good | {"starts": [0, 0], "total": 2},
        good | {"finals": [0, 0]},
        good | {"finals": [0, 9]},
        good | {"finals": [], "table": [], "total": 0},
        good | {"finals": [], "table": [[]], "total": 0},
        good | {"table": [[1], [9]]},
        {
            "adjacency": [[1, 1], []],
            "finals": [1],
            "starts": [0],
            "table": [[0, 1], [2, 0]],
            "depth": 1,
            "total": 2,
        },
    ]

    def execute(value: dict[str, object]) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        return result.returncode, result.stdout

    assert execute(good) == (0, b"accepted\n")
    assert execute(good | {"set_graph": False}) == (0, b"accepted\n")
    assert execute(good | {"set_graph": True}) == (0, b"set-graph-accepted\n")
    for value in cases:
        assert execute(value) == (0, b"accepted\n")
        assert execute(value | {"set_graph": True}) == (1, b"rejected\n")
    assert execute(good | {"set_graph": "true"}) == (1, b"rejected\n")


def test_set_graph_host_preserves_empty_and_unordered_graphs() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER"))
    assert checked_path_count(((False,),), (), binary) == 0
    assert checked_path_count(((True,),), (), binary) == 1
    assert checked_path_count(((True,), (False,)), (((0,),),), binary) == 0
    assert checked_path_count(((True,), (True, True)), (((1, 0),),), binary) == 2


def test_set_graph_host_rejects_legacy_acknowledgement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def legacy(*args: object, **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args=[], returncode=0, stdout=b"accepted\n")

    monkeypatch.setattr(subprocess, "run", legacy)
    with pytest.raises(ValueError, match="checker refused"):
        checked_path_count(((True,),), (), Path("legacy-checker"))


def test_count_checker_rejects_altered_table_and_transition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER"))
    original = subprocess.run
    requests = []

    def capture(
        args: list[str],
        *,
        input: bytes,
        capture_output: bool,
        check: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[bytes]:
        requests.append(json.loads(input))
        return original(
            args,
            input=input,
            capture_output=capture_output,
            check=check,
            timeout=timeout,
        )

    monkeypatch.setattr(subprocess, "run", capture)
    assert checked_path_count(((True,), (True,)), (((0,),),), binary) == 1
    for mutation in ("total", "table", "edge"):
        changed = json.loads(json.dumps(requests[0]))
        if mutation == "total":
            changed["total"] += 1
        elif mutation == "table":
            changed["table"][0][1] = 0
        else:
            changed["adjacency"][0] = []
        result = original(
            [str(binary)],
            input=json.dumps(changed).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"


def test_retained_count_is_checked_with_score_certificates() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_score_certification import (
        certify_abborrtjarne,
    )

    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER"))
    score_binary = os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER")
    if score_binary is None:
        pytest.skip("Compiled chronology score checker was not selected")
    result = certify_abborrtjarne(ROOT, Path(score_binary), count_checker=binary)
    assert len(result) == 6
    assert all(
        row.bounds.path_count == 123480 and row.bounds.path_count_certified
        for row in result
    )


def test_equal_path_totals_do_not_identify_the_same_graph() -> None:
    from fractions import Fraction

    from bijux_pollenomics_dev.lra_validation.chronology_path_count import (
        checked_path_count_with_identity,
    )
    from bijux_pollenomics_dev.lra_validation.chronology_score import (
        certified_layered_bounds,
    )

    count_binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER"))
    score_binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"))
    admitted = ((True, True), (True, True))
    direct = (((0,), (1,)),)
    crossed = (((1,), (0,)),)
    count = checked_path_count_with_identity(admitted, direct, count_binary)
    score = certified_layered_bounds(
        ((Fraction(), Fraction()), (Fraction(), Fraction())), crossed, score_binary
    )
    assert count.total == score.path_count == 2
    assert count.graph != score.graph
    matching = checked_path_count_with_identity(admitted, crossed, count_binary)
    assert matching.graph == score.graph

    # The count checker retains unreachable nodes; the score checker omits them.
    # Their common source-reachable graph must still have the same identity.
    one_edge = (((0,),),)
    count_with_unreachable = checked_path_count_with_identity(
        ((True,), (True, True)), one_edge, count_binary
    )
    score_with_unreachable = certified_layered_bounds(
        ((Fraction(),), (Fraction(), Fraction())), one_edge, score_binary
    )
    assert count_with_unreachable.graph == score_with_unreachable.graph


def test_source_account_refuses_equal_count_with_changed_graph(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    from bijux_pollenomics_dev.lra_validation.chronology_path_count import (
        CheckedPathCount,
        checked_path_count_with_identity,
    )
    from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order import (
        joint_score_certification as source,
    )

    count_binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER"))
    score_binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"))
    original = checked_path_count_with_identity

    def changed(
        admitted: tuple[tuple[bool, ...], ...],
        successors: tuple[tuple[tuple[int, ...], ...], ...],
        binary: Path,
    ) -> CheckedPathCount:
        result = original(admitted, successors, binary)
        return replace(result, graph=replace(result.graph, edges=()))

    monkeypatch.setattr(source, "checked_path_count_with_identity", changed)
    with pytest.raises(ValueError, match="count or graph differs"):
        source.certify_abborrtjarne(ROOT, score_binary, count_checker=count_binary)
