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
