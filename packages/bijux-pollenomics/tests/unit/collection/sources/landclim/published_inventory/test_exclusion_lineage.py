"""Every retained LandClim archive exclusion traces to paired native rows."""

from __future__ import annotations

import json
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[8]
OWNER = ROOT / "reports/science/publication-correspondence/published-inventory"


def test_exclusion_ledger_replays_exact_source_rows() -> None:
    build = runpy.run_path(str(OWNER / "replay.py"))["build_exclusion_ledger"]
    ledger = build(
        ROOT / "data/landclim/raw",
        predecessor_receipt=ROOT
        / "data/landclim/provenance/landclim-raw-predecessor.json",
    )

    assert ledger["evidence_role"] == "published_reconstruction_comparison_target"
    assert ledger["value_unit"] == "percentage_cover"
    assert len(ledger["coordinate_refusals"]) == 150
    assert len(ledger["negative_means"]) == 3
    assert len({row["cell_id"] for row in ledger["coordinate_refusals"]}) == 6
    assert all(
        row["reason"] == "published_coordinates_missing"
        and row["mean_source_locator"]
        and row["standard_error_source_locator"]
        for row in ledger["coordinate_refusals"]
    )
    assert {row["variable"] for row in ledger["negative_means"]} == {
        "Castanea",
        "Picea",
        "TBE1",
    }
    assert all(row["mean_token"].startswith("-") for row in ledger["negative_means"])
    assert ledger == json.loads((OWNER / "exclusion-lineage.json").read_text())


def test_replay_refuses_an_unbound_predecessor(tmp_path: Path) -> None:
    build = runpy.run_path(str(OWNER / "replay.py"))["build_exclusion_ledger"]
    predecessor = tmp_path / "predecessor.json"
    predecessor.write_bytes(b"{}")

    with pytest.raises(ValueError, match="receipt no longer matches"):
        build(ROOT / "data/landclim/raw", predecessor_receipt=predecessor)
