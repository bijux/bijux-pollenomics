"""Verify the retained persistence split with the compiled Lean checker."""

import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.nordic.swedish_persistence import (
    retained_comparison,
)

ROOT = Path(__file__).resolve().parents[4]


def selected_checker(path: str | None) -> Path:
    if path is None:
        pytest.skip("Compiled persistence separation checker was not selected")
    return Path(path)


def test_retained_persistence_separation() -> None:
    result = retained_comparison(
        ROOT,
        checker=selected_checker(
            os.environ.get("BIJUX_LRA_PERSISTENCE_SEPARATION_CHECKER")
        ),
    )
    assert result["formal_separation_checked"] is True
    assert result["prepared_training_roster"]["prediction_rows"] == 153
    assert result["matched_count"] == 48
    assert result["matched_by_site"] == {"13338": 19, "28869": 18, "28872": 11}


def test_separation_refuses_wrong_site_equal_age_and_target_training() -> None:
    binary = selected_checker(
        os.environ.get("BIJUX_LRA_PERSISTENCE_SEPARATION_CHECKER")
    )
    row = {
        "targetSite": "site:a",
        "olderSite": "site:a",
        "targetBin": -1,
        "olderBin": 0,
        "trainingSites": ["site:b"],
    }

    def run(value: dict[str, object]) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [binary],
            input=json.dumps({"rows": [value]}).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )

    accepted = run(row)
    assert (accepted.returncode, accepted.stdout) == (
        0,
        b"persistence-separation-accepted\n",
    )
    for mutation in (
        {"olderSite": "site:b"},
        {"olderBin": -1},
        {"olderBin": -2},
        {"trainingSites": ["site:a"]},
    ):
        result = run({**row, **mutation})
        assert result.returncode != 0
        assert result.stdout == b"rejected\n"
