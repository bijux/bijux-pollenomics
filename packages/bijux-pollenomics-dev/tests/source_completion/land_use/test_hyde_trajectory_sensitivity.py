"""Verify retained country trajectory extrema and strict-switch controls."""

from __future__ import annotations

from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion import (
    hyde_trajectory_sensitivity as sensitivity,
)

ROOT = Path(__file__).resolve().parents[5]
SOURCE = ROOT / "docs/report/regions/nordic/hyde-country-cropland/country-years.csv"


def checker_path() -> Path:
    checker = os.environ.get("BIJUX_LRA_HYDE_TRAJECTORY_CHECKER")
    if not checker:
        pytest.skip("The compiled HYDE trajectory checker was not supplied")
    return Path(checker)


def test_equal_values_do_not_count_as_falls() -> None:
    table = [[Decimal("1.00")] * 3 for _ in range(7)]
    assert sensitivity._statistics(table, (0, 1, 1, 2, 2, 2, 0)) == (3, 0)


def test_source_identity_drift_is_refused() -> None:
    with pytest.raises(ValueError, match="source identity"):
        sensitivity._rows(b"not the pinned source")


def test_compiled_trajectory_checker_controls() -> None:
    path = os.environ.get("BIJUX_LRA_HYDE_TRAJECTORY_CHECKER")
    if not path:
        pytest.skip("The compiled HYDE trajectory checker was not supplied")
    checker = Path(path)
    request: dict[str, Any] = {
        "rows": [{"values": [1, 1, 1]}] * 7,
        "scenario": 0,
        "budget": 1,
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=False,
        timeout=20,
    )
    assert result.returncode == 0 and not result.stderr
    assert json.loads(result.stdout) == {"score": 0, "trace": [0] * 7}
    for mutation in (
        {"rows": [{"values": [0, 0, 0]}] * 6},
        {"rows": [{"values": [-1, 0, 0]}] * 7},
        {"rows": [{"values": [0, 0]}] * 7},
        {"scenario": 3},
        {"budget": 7},
    ):
        malformed = dict(request)
        malformed.update(mutation)
        refused = subprocess.run(
            [str(checker)],
            input=json.dumps(malformed),
            text=True,
            capture_output=True,
            check=False,
            timeout=20,
        )
        assert refused.returncode != 0 and refused.stdout == "rejected\n"


def test_retained_country_trajectories_and_all_paths() -> None:
    report = sensitivity.analyze(SOURCE, checker_path())
    rows = cast(list[dict[str, Any]], report["countries"])
    countries = {row["country"]: row for row in rows}
    assert all(row["paths_enumerated"] == 2187 for row in countries.values())
    assert all(int(row["integer_scale"]) > 0 for row in countries.values())
    assert all(len(row["encoded_table_sha256"]) == 64 for row in countries.values())
    assert countries["DK"]["named_falls"] == {"lower": 0, "base": 0, "upper": 0}
    assert [x["maximum_falls"] for x in countries["DK"]["budgets"][:3]] == [0, 1, 2]
    assert countries["SE"]["named_falls"] == {"lower": 2, "base": 2, "upper": 3}
    assert [x["maximum_falls"] for x in countries["SE"]["budgets"][:3]] == [3, 3, 4]
    assert "redistribution review remains pending" in cast(str, report["rights"])


def test_spoofed_checker_cannot_bypass_trace_controls(tmp_path: Path) -> None:
    checker = tmp_path / "checker"
    checker.write_text('#!/bin/sh\nprintf \'{"score":0,"trace":[0,0,0,0,0,0,0]}\\n\'\n')
    checker.chmod(0o755)
    with pytest.raises(ValueError, match="not feasible|exhaustive"):
        sensitivity.analyze(SOURCE, checker)


def test_duplicate_checker_response_is_refused(tmp_path: Path) -> None:
    checker = tmp_path / "checker"
    checker.write_text(
        '#!/bin/sh\nprintf \'{"score":0,"score":0,"trace":[0,0,0,0,0,0,0]}\\n\'\n',
        encoding="utf-8",
    )
    checker.chmod(0o755)
    with pytest.raises(ValueError, match="response is invalid"):
        sensitivity.analyze(SOURCE, checker)
