"""Source-bound sample roster and independent interval winner certificates."""

from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.adna import oldest_cattle as source

ROOT = Path(__file__).resolve().parents[5]


def checker(value: str | None) -> Path:
    if not value:
        pytest.skip("Compiled interval-winners checker was not selected")
    return Path(value)


def run(
    binary: Path, claims: list[dict[str, Any]]
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(binary)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )


def test_interval_winner_protocol() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_INTERVAL_WINNERS_CHECKER"))
    claim: dict[str, Any] = {
        "lower": 5,
        "upper": 10,
        "others": [[10, 12], [1, 4]],
        "possible": True,
        "necessary": False,
    }
    assert (run(binary, [claim]).returncode, run(binary, [claim]).stdout) == (
        0,
        b"interval-winners-accepted\n",
    )
    permuted = deepcopy(claim)
    permuted["others"].reverse()
    assert run(binary, [permuted]).returncode == 0
    for changed in (
        {**claim, "possible": False},
        {**claim, "necessary": True},
        {**claim, "lower": 11},
        {**claim, "others": [[4, 1]]},
    ):
        result = run(binary, [changed])
        assert (result.returncode, result.stdout) == (1, b"rejected\n")
    separated = {
        "lower": 5,
        "upper": 10,
        "others": [[1, 4]],
        "possible": True,
        "necessary": True,
    }
    assert run(binary, [separated]).returncode == 0
    assert run(binary, []).returncode == 1
    intervals = [(lo, hi) for lo in range(4) for hi in range(lo, 4)]
    exhaustive = []
    for (lo, hi), (rlo, rhi) in product(intervals, repeat=2):
        choices = [(x, y) for x in range(lo, hi + 1) for y in range(rlo, rhi + 1)]
        exhaustive.append(
            {
                "lower": lo,
                "upper": hi,
                "others": [[rlo, rhi]],
                "possible": any(x >= y for x, y in choices),
                "necessary": all(x > y for x, y in choices),
            }
        )
    assert run(binary, exhaustive).returncode == 0
    altered = deepcopy(exhaustive)
    altered[0]["necessary"] = not altered[0]["necessary"]
    assert run(binary, altered).returncode == 1


def test_retained_cattle_owners() -> None:
    result = source.source_report(
        ROOT, checker(os.environ.get("BIJUX_LRA_INTERVAL_WINNERS_CHECKER"))
    )
    groups = {group["country"]: group for group in result["groups"]}
    sweden, denmark = groups["Sweden"], groups["Denmark"]
    assert sweden["oldest_range_bp"] == [9434, 9657]
    assert [row["possible_oldest"] for row in sweden["samples"]] == [True, True]
    assert not any(row["necessarily_unique"] for row in sweden["samples"])
    assert denmark["oldest_range_bp"] == [7976, 8173]
    assert [row["necessarily_unique"] for row in denmark["samples"]] == [
        True,
        False,
        False,
    ]
    assert [row["precision"] for row in denmark["samples"]] == [
        "sample_precise_interval",
        "sample_approximate_or_modeled",
        "sample_approximate_or_modeled",
    ]
    for group in groups.values():
        for row in group["samples"]:
            witness = row["witness_bp"]
            if row["possible_oldest"]:
                assert set(witness) == {sample["owner"] for sample in group["samples"]}
                for sample in group["samples"]:
                    assert (
                        sample["lower"] <= witness[sample["owner"]] <= sample["upper"]
                    )
                    assert witness[sample["owner"]] <= witness[row["owner"]]
            else:
                assert witness is None
    assert result["excluded_paper_only"]["interval_bp"] == [10422, 10751]
    assert result["excluded_paper_only"]["identity_resolution"] == "provisional"
    assert "Fre1" in result["scope"]


@pytest.mark.parametrize(
    "mutation", ["missing", "duplicate", "project", "invalid_interval"]
)
def test_unowned_or_invalid_source_is_refused(
    monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    original = source._load

    def altered(repository: Path, path: Path) -> dict[str, Any]:
        data = deepcopy(original(repository, path))
        if path.name == "sweden_animal_adna_v66_summary.json":
            rows = data["sample_rows"]
            selected = next(
                row for row in rows if row["sample_record_id"].endswith("115574441")
            )
            if mutation == "missing":
                rows.remove(selected)
            elif mutation == "duplicate":
                rows.append(deepcopy(selected))
            elif mutation == "project":
                selected["project_accession"] = "other"
        elif path == source.CHRONOLOGY and mutation == "invalid_interval":
            next(
                row
                for row in data["rows"]
                if row["repo_stable_sample_id"].endswith("115574441")
            )["time_start_bp"] = 10000
        return data

    monkeypatch.setattr(source, "_load", altered)
    with pytest.raises(ValueError):
        source.source_report(ROOT, Path("unused"))


def test_changed_source_bytes_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(source.SOURCES, source.CHRONOLOGY, "0" * 64)
    with pytest.raises(ValueError, match="Pinned source differs"):
        source.source_report(ROOT, Path("unused"))
