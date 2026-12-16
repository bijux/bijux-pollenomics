"""Conditional distinct-sample requirements for marked windows."""

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics.collection.sources.landclim.study_inventory import (
    LandClimStudyInventoryRefusal,
    read_landclim_study_inventory,
)
from bijux_pollenomics.collection.sources.landclim.study_inventory.window_evidence import (
    SequenceWindowEvidence,
    bind_exported_window_evidence,
)
from bijux_pollenomics.collection.sources.landclim.study_inventory.window_sample_support import (
    checked_marked_window_sample_support,
)


def test_compiled_sample_count_support_for_retained_and_synthetic_windows() -> None:
    """Check source flags and adversarial half-open lattice controls."""
    checker = os.environ.get("BIJUX_LRA_DEPTH_ORDER_CHECKER")
    if not checker:
        pytest.skip("formal depth-order checker not selected")
    row = SequenceWindowEvidence(
        "synthetic",
        "example!1",
        2,
        "2",
        (("0-100", "B"), ("100-350", "L")),
        reported_sample_count="1",
    )

    def screen(value: SequenceWindowEvidence, scale: int = 1) -> str:
        return checked_marked_window_sample_support(
            value, checker, convention="hypothetical-half-open", ticks_per_year=scale
        ).disposition

    receipt = checked_marked_window_sample_support(
        row, checker, convention="hypothetical-half-open", ticks_per_year=2
    )
    assert receipt.convention == "hypothetical-half-open"
    assert receipt.ticks_per_year == 2
    assert receipt.marked_windows == ("0-100", "100-350")
    assert screen(row) == "assumptions-inconsistent"
    assert screen(replace(row, reported_sample_count="2"), 10) == "inconclusive"
    for value in (None, "", "-1", "1.5", "NaN"):
        assert screen(replace(row, reported_sample_count=value)) == "count-unavailable"
    with pytest.raises(LandClimStudyInventoryRefusal, match="lattice"):
        screen(row, 0)
    with pytest.raises(LandClimStudyInventoryRefusal, match="lattice"):
        screen(row, True)
    with pytest.raises(LandClimStudyInventoryRefusal, match="convention"):
        checked_marked_window_sample_support(
            row, checker, convention="source", ticks_per_year=1
        )
    with pytest.raises(LandClimStudyInventoryRefusal, match="duplicate"):
        screen(replace(row, window_flags=(("0-100", "B"), ("0-100", "L"))))
    bad = {
        "bands": [{"lower": 0, "upper": 100}, {"lower": 100, "upper": 349}],
        "indices": [0, 1],
        "ticks": [0, 100],
    }
    result = subprocess.run(
        [checker], input=json.dumps(bad).encode(), capture_output=True, check=False
    )
    assert result.returncode != 0

    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    inventory = read_landclim_study_inventory(
        root / "data/landclim/raw",
        predecessor_receipt=root
        / "data/landclim/provenance/landclim-raw-predecessor.json",
    )
    evidence = bind_exported_window_evidence(
        inventory,
        (
            root / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
        ).read_bytes(),
    )
    rows = {item.record_id: item for item in evidence.sequences}
    for name in ("EXHU", "ROGB"):
        item = rows["937075:" + name]
        assert screen(item) == "inconclusive"
        assert (
            screen(replace(item, reported_sample_count="0"))
            == "assumptions-inconsistent"
        )
