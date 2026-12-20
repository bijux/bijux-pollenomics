"""Source-bound and adversarial controls for onset-lag certificates."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.lra_validation.change_time_challenge import (
    build_change_time_challenge,
)
from bijux_pollenomics_dev.lra_validation.propagation.onset_lags import bracket, inspect
from bijux_pollenomics_dev.lra_validation.propagation_challenge import (
    build_propagation_challenge,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())


def test_compiled_onset_lags_match_synthetic_consumers() -> None:
    """Check all directed edges from source-identical maintained producers."""
    checker = os.environ.get("BIJUX_LRA_ONSET_LAG_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_ONSET_LAG_CHECKER is not configured")
    for name, build in (
        ("propagation", build_propagation_challenge),
        ("change-time", build_change_time_challenge),
    ):
        expected = json.loads(
            (
                ROOT / "docs/report/synthetic-validation" / name / "report.json"
            ).read_text()
        )
        assert json.loads(json.dumps(build())) == expected
    result = inspect(ROOT, checker)
    assert (
        result["edge_count"],
        result["reversal_possible"],
        result["guaranteed_within_limit"],
    ) == (164, 136, 16)
    assert result["change_time_bracket"] == (5500, 5549)


def _sample(
    identity: str, younger: object, older: object, value: object
) -> dict[str, object]:
    return {
        "observation_id": identity,
        "younger_bp": younger,
        "older_bp": older,
        "value": value,
    }


def test_brackets_ties_missing_and_inconsistency() -> None:
    assert (
        bracket(
            [_sample("negative", 101, 101, 0), _sample("positive", 100, 100, 1)]
        ).lower,
        bracket(
            [_sample("negative", 101, 101, 0), _sample("positive", 100, 100, 1)]
        ).upper,
    ) == (100, 100)
    for samples in (
        [_sample("n", 100, 100, 0), _sample("p", 100, 100, 1)],
        [_sample("n", None, None, 0), _sample("p", 100, 100, 1)],
        [_sample("x", 101, 101, 0), _sample("x", 100, 100, 1)],
        [_sample("n", True, 101, 0), _sample("p", 100, 100, 1)],
        [_sample("p", 100, 100, 1)],
    ):
        with pytest.raises(ValueError):
            bracket(samples)


def test_checker_refuses_forged_bounds_and_flags() -> None:
    checker = os.environ.get("BIJUX_LRA_ONSET_LAG_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_ONSET_LAG_CHECKER is not configured")
    case = {
        "sourceLower": 10,
        "sourceUpper": 12,
        "targetLower": 9,
        "targetUpper": 10,
        "minimum": 0,
        "maximum": 3,
        "limit": 3,
        "reversal": False,
        "guaranteed": True,
    }

    def run(rows: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [checker],
            input=json.dumps({"cases": rows}),
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )

    assert run([case]).returncode == 0
    tie = {
        **case,
        "sourceLower": 10,
        "sourceUpper": 10,
        "targetLower": 10,
        "targetUpper": 10,
        "minimum": 0,
        "maximum": 0,
        "reversal": False,
        "guaranteed": True,
    }
    reversed_onset = {
        **tie,
        "sourceLower": 9,
        "sourceUpper": 9,
        "minimum": -1,
        "maximum": -1,
        "reversal": True,
        "guaranteed": False,
    }
    assert run([tie, reversed_onset]).returncode == 0
    intervals = [(lo, hi) for lo in range(4) for hi in range(lo, 4)]
    exhaustive = []
    for sl, su in intervals:
        for tl, tu in intervals:
            lags = {s - t for s in range(sl, su + 1) for t in range(tl, tu + 1)}
            exhaustive.append(
                {
                    "sourceLower": sl,
                    "sourceUpper": su,
                    "targetLower": tl,
                    "targetUpper": tu,
                    "minimum": min(lags),
                    "maximum": max(lags),
                    "limit": 2,
                    "reversal": any(x < 0 for x in lags),
                    "guaranteed": all(0 <= x <= 2 for x in lags),
                }
            )
    assert run(exhaustive).returncode == 0
    for invalid in (
        [],
        [{**case, "minimum": -1}],
        [{**case, "reversal": True}],
        [{**case, "guaranteed": False}],
        [{**case, "sourceLower": 13}],
        [{**case, "limit": True}],
        [case] * 257,
    ):
        assert run(invalid).returncode != 0


def test_changed_source_identity_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "docs/report/synthetic-validation/propagation/report.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(
        (ROOT / "docs/report/synthetic-validation/propagation/report.json").read_bytes()
        + b" "
    )
    with pytest.raises(ValueError, match="source report identity"):
        inspect(tmp_path, "unreachable-checker")
    path.write_bytes(
        (ROOT / "docs/report/synthetic-validation/propagation/report.json").read_bytes()
    )
    changed = tmp_path / "docs/report/synthetic-validation/change-time/report.json"
    changed.parent.mkdir(parents=True)
    changed.write_bytes(
        (ROOT / "docs/report/synthetic-validation/change-time/report.json").read_bytes()
        + b" "
    )
    with pytest.raises(ValueError, match="source report identity"):
        inspect(tmp_path, "unreachable-checker")


def test_wrong_acknowledgment_is_refused(tmp_path: Path) -> None:
    executable = tmp_path / "checker"
    executable.write_text("#!/bin/sh\nprintf 'accepted\\n'\n")
    executable.chmod(0o700)
    with pytest.raises(ValueError, match="checker refused"):
        inspect(ROOT, str(executable))
