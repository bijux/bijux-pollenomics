"""Check source-bound shared-history frontiers and exact checker controls."""

from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import (
    hyde_shared_frontier as source,
)
from bijux_pollenomics_dev.source_completion import (
    hyde_trajectory_sensitivity as trajectory,
)

ROOT = Path(__file__).resolve().parents[5]
COUNTRY_YEARS = (
    ROOT / "docs/report/regions/nordic/hyde-country-cropland/country-years.csv"
)


def checker(selected: str | None) -> Path:
    """Select the governed checker supplied by the formal gate."""
    if selected is None:
        pytest.skip("Compiled shared frontier checker not selected")
    return Path(selected)


def test_retained_shared_frontier_and_cli() -> None:
    """Bind the actual pinned roster, scenarios and all represented histories."""
    executable = checker(os.environ.get("BIJUX_LRA_HYDE_SHARED_FRONTIER_CHECKER"))
    report = source.analyze(COUNTRY_YEARS, executable)
    assert report["countries"] == ["DK", "FI", "NO", "SE"]
    assert report["country_iso_codes"] == {
        "DK": "208",
        "FI": "246",
        "NO": "578",
        "SE": "752",
    }
    indexed = trajectory._rows(COUNTRY_YEARS.read_bytes())
    vectors = set()
    for path in product(range(3), repeat=len(trajectory.YEARS)):
        if sum(a != b for a, b in zip(path, path[1:], strict=False)) > 3:
            continue
        vectors.add(
            tuple(
                sum(
                    indexed[
                        country,
                        trajectory.YEARS[i - 1],
                        trajectory.SCENARIOS[path[i - 1]],
                    ]
                    > indexed[
                        country, trajectory.YEARS[i], trajectory.SCENARIOS[path[i]]
                    ]
                    for i in range(1, len(path))
                )
                for country in trajectory.COUNTRIES
            )
        )
    expected = sorted(
        vector
        for vector in vectors
        if not any(
            other != vector and all(a >= b for a, b in zip(other, vector, strict=True))
            for other in vectors
        )
    )
    entries = report["frontier"]
    if not isinstance(entries, list):
        pytest.fail("Source-bound frontier has an invalid shape")
    if (
        report["distinct_score_vectors"] != len(vectors)
        or [tuple(row["declines"]) for row in entries] != expected
    ):
        pytest.fail("Source-bound frontier differs from independent enumeration")
    assert "masks are not compared" in str(report["support_scope"])
    assert len(str(report["encoded_request_sha256"])) == 64
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            source.__name__,
            "--country-years",
            str(COUNTRY_YEARS),
            "--checker",
            str(executable),
        ],
        capture_output=True,
        check=False,
        timeout=30,
    )
    if run.returncode != 0 or json.loads(run.stdout) != report:
        pytest.fail("Source-bound frontier CLI differs from the account")


def test_all_supported_budgets_and_source_refusals(tmp_path: Path) -> None:
    """Count all feasible shared paths without inventing raster support."""
    binary = checker(os.environ.get("BIJUX_LRA_HYDE_SHARED_FRONTIER_CHECKER"))
    counts = [
        source.analyze(COUNTRY_YEARS, binary, budget=budget)["feasible_histories"]
        for budget in range(7)
    ]
    assert counts == [3, 39, 219, 699, 1419, 1995, 2187]
    for invalid in (True, -1, 7):
        with pytest.raises(ValueError, match="budget"):
            source.analyze(COUNTRY_YEARS, binary, budget=invalid)
    altered = tmp_path / "country-years.csv"
    altered.write_bytes(COUNTRY_YEARS.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="source identity"):
        source.analyze(altered, binary)


def test_checker_rejects_incomplete_frontier_and_forged_histories() -> None:
    """Refuse altered data shapes, scores, budgets and witness paths."""
    binary = checker(os.environ.get("BIJUX_LRA_HYDE_SHARED_FRONTIER_CHECKER"))
    table = [[0, 0, 0] for _ in range(7)]
    request: dict[str, Any] = {
        "tables": [deepcopy(table) for _ in range(4)],
        "budget": 0,
        "claimed": [[0, 0, 0, 0]],
        "witnesses": [[0] * 7],
    }

    def run(value: dict[str, Any]) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        return result.returncode, result.stdout

    assert run(request) == (0, b"shared-frontier-accepted\n")
    invalid = []
    for field, value in (
        ("claimed", []),
        ("claimed", [[0, 0, 0, 0], [0, 0, 0, 0]]),
        ("claimed", [[1, 0, 0, 0]]),
        ("witnesses", [[0, 0, 0, 0, 0, 0, 1]]),
        ("witnesses", [[0, 0, 0, 0, 0, 0, 3]]),
        ("witnesses", []),
        ("budget", 7),
    ):
        changed = deepcopy(request)
        changed[field] = value
        invalid.append(changed)
    changed = deepcopy(request)
    changed["tables"][0].pop()
    invalid.append(changed)
    changed = deepcopy(request)
    changed["tables"][0][0][0] = 1
    invalid.append(changed)
    for changed in invalid:
        assert run(changed) == (1, b"rejected\n")

    first = [[1, 1, 1] for _ in range(7)]
    second = deepcopy(first)
    first[0][0] = 2
    second[0][1] = 2
    tradeoff: dict[str, Any] = {
        "tables": [first, second, deepcopy(table), deepcopy(table)],
        "budget": 0,
        "claimed": [[1, 0, 0, 0], [0, 1, 0, 0]],
        "witnesses": [[0] * 7, [1] * 7],
    }
    assert run(tradeoff) == (0, b"shared-frontier-accepted\n")
    omitted = deepcopy(tradeoff)
    omitted["claimed"].pop()
    omitted["witnesses"].pop()
    assert run(omitted) == (1, b"rejected\n")
    swapped = deepcopy(tradeoff)
    swapped["witnesses"].reverse()
    assert run(swapped) == (1, b"rejected\n")
