"""Check retained Krageholm owner windows and constructive relabel controls."""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.regional_source_support import (
    PROTOCOL,
    SOURCE,
    project,
)
from bijux_pollenomics_dev.essd_reproduction.physical_forward.inputs import decode
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.krageholm_denominator_sensitivity import (
    assess,
    comparison_table,
    requests,
)

ROOT = Path(__file__).resolve().parents[5]


def inputs() -> tuple[bytes, dict, Path, Path]:
    panel = os.environ.get("BIJUX_LRA_KRAGEHOLM_PANEL_CHECKER")
    relabel = os.environ.get("BIJUX_LRA_TWO_TAXON_RELABEL_CHECKER")
    if not panel or not relabel:
        pytest.skip("The compiled formal checkers were not supplied")
    raw_path = Path(os.environ.get("BIJUX_KRAG_SOURCE", str(ROOT / SOURCE["path"])))
    return (
        raw_path.read_bytes(),
        json.loads((ROOT / PROTOCOL).read_bytes()),
        Path(panel),
        Path(relabel),
    )


def accepted(binary: Path, payload: dict) -> bool:
    result = subprocess.run(
        [str(binary)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert result.stdout.strip() in {"accepted", "rejected"}
    return result.returncode == 0 and result.stdout.strip() == "accepted"


def test_source_roster_and_displayed_count_direction() -> None:
    raw, protocol, panel, relabel = inputs()
    assert str(panel) == os.environ["BIJUX_LRA_KRAGEHOLM_PANEL_CHECKER"]
    result = assess(raw, protocol, panel_checker=panel, relabel_checker=relabel)
    roster = result["roster"]
    assert len(roster["owners"]) == 96 and roster["outside"] == 77
    assert roster["windows"][2]["ids"] == [233260, 233261, 233262]
    assert roster["windows"][2]["focal"] == 204
    assert roster["windows"][2]["other"] == 81
    assert roster["windows"][2]["total"] == 2976
    assert roster["windows"][3]["focal"] == 135
    assert roster["windows"][3]["other"] == 35
    assert roster["windows"][3]["total"] == 2097
    assert result["comparisons"][2]["panel_difference"] == "-253/3230"
    assert result["comparisons"][2]["full_difference"] == "241/57784"
    report = (
        ROOT
        / "reports/science/pollen-reconstruction/krageholm-regional-source-support/README.md"
    ).read_text()
    displayed = report.split("<!-- krageholm-denominator-sensitivity:begin -->\n", 1)[1]
    displayed = displayed.split("\n<!-- krageholm-denominator-sensitivity:end -->", 1)[
        0
    ]
    assert displayed == comparison_table(result)

    moved = deepcopy(roster)
    next(row for row in moved["owners"] if row["id"] == 233262)["age"] = 4200
    assert not accepted(panel, moved)
    missing = deepcopy(roster)
    next(row for row in missing["owners"] if row["id"] == 233262)["other"] = None
    assert not accepted(panel, missing)
    duplicate = deepcopy(roster)
    duplicate["owners"].append(deepcopy(duplicate["owners"][0]))
    assert not accepted(panel, duplicate)
    with pytest.raises(ValueError, match="source bytes"):
        assess(raw + b" ", protocol, panel_checker=panel, relabel_checker=relabel)


def test_relabel_witnesses_are_allocated_to_source_owners() -> None:
    raw, protocol, panel, relabel = inputs()
    assert str(relabel) == os.environ["BIJUX_LRA_TWO_TAXON_RELABEL_CHECKER"]
    result = assess(raw, protocol, panel_checker=panel, relabel_checker=relabel)
    assert [pair["checker"]["budget"] for pair in result["comparisons"]] == [
        37,
        41,
        14,
        15,
        3,
    ]
    owners = {row["id"]: row for row in result["roster"]["owners"]}
    for pair in result["comparisons"]:
        for side in ("younger", "older"):
            entries = pair[f"{side}_witness"]
            assert sum(abs(e["focal_change"]) for e in entries) == abs(
                pair["checker"][f"{side}Shift"]
            )
            assert (
                sum(e["focal_change"] for e in entries)
                == pair["checker"][f"{side}Shift"]
            )
            lower, upper = pair[f"{side}_window"]
            for entry in entries:
                owner = owners[entry["sample_id"]]
                assert lower <= owner["age"] < upper
                change = entry["focal_change"]
                assert owner["focal"] + change >= 0 and owner["other"] - change >= 0
        assert accepted(relabel, pair["checker"])
    control = deepcopy(result["comparisons"][-1]["checker"])
    control.update(budget=2, youngerShift=1, olderShift=-1)
    assert not accepted(relabel, control)


def test_incomplete_in_window_source_panel_is_not_silently_filled() -> None:
    raw, protocol, _, _ = inputs()
    source = decode(raw)
    site = next(
        row["site"]
        for row in source["rows"]
        if row["site"]["dataset"]["datasetid"] == 23013
    )
    sample = next(
        row
        for row in site["collectionunit"]["dataset"]["samples"]
        if row["sampleid"] == 233262
    )
    sample["datum"] = [
        row for row in sample["datum"] if row.get("variablename") != "Ulmus"
    ]
    account = project(source, protocol)
    with pytest.raises(ValueError, match="six-window support"):
        requests(account)
