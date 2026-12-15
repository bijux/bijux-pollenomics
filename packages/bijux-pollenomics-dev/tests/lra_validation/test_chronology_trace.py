"""Check node-wise recurrence certificates and retained source traces."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.lra_validation.chronology_score import (
    certified_layered_bounds,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_score_certification import (
    certify_abborrtjarne,
)

ROOT = Path(__file__).resolve().parents[4]


def binaries(trace: str | None, score: str | None) -> tuple[Path, Path]:
    if trace is None or score is None:
        pytest.skip("Compiled trace and score checkers were not selected")
    return Path(trace), Path(score)


def test_trace_rejects_changed_parent_rank_and_score(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace, score = binaries(
        os.environ.get("BIJUX_LRA_CHRONOLOGY_TRACE_CHECKER"),
        os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"),
    )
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
        if args == [str(trace)]:
            requests.append(json.loads(input))
        return original(
            args,
            input=input,
            capture_output=capture_output,
            check=check,
            timeout=timeout,
        )

    monkeypatch.setattr(subprocess, "run", capture)
    layers = ((Fraction(0), Fraction(1)), (Fraction(2), Fraction(-1)))
    edges = (((0, 1), (0, 1)),)
    result = certified_layered_bounds(layers, edges, score, trace_checker=trace)
    assert result.trace_certified and result.minimum == -1 and result.maximum == 3
    for mutation in ("parent", "rank", "score"):
        changed = json.loads(json.dumps(requests[0]))
        if mutation == "parent":
            changed["lowerParents"][-1] = len(changed["ranks"]) - 1
        elif mutation == "rank":
            changed["ranks"][-1] = 0
        else:
            changed["graph"]["weights"][-1] += 1
        response = original(
            [str(trace)],
            input=json.dumps(changed).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert response.returncode != 0 and response.stdout == b"rejected\n"
    with pytest.raises(ValueError, match="trace checker refused"):
        certified_layered_bounds(layers, edges, score, trace_checker=score)
    assert not certified_layered_bounds(layers, edges, score).trace_certified


def test_retained_six_node_recurrences() -> None:
    trace, score = binaries(
        os.environ.get("BIJUX_LRA_CHRONOLOGY_TRACE_CHECKER"),
        os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"),
    )
    rows = certify_abborrtjarne(ROOT, score, trace_checker=trace)
    assert len(rows) == 6 and all(row.bounds.trace_certified for row in rows)
    assert all(row.bounds.path_count == 123480 for row in rows)
