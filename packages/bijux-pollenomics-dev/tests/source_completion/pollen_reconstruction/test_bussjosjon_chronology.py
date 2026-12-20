"""Verify retained chronology claims and unavailable transfer correspondence."""

from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bussjosjon_chronology import (
    SOURCES,
    inspect,
)

ROOT = Path(__file__).resolve().parents[5]


def test_retained_controls_and_fixed_comparison() -> None:
    result = inspect(ROOT)
    assert result["dataset_id"] == 53995
    assert result["chronology_id"] == 38418
    assert result["control_types"] == {"Radiocarbon": 8, "Core top": 1, "Lead-210": 1}
    assert all(row["lab_id"] is None for row in result["controls"])
    assert all(row["raw_geochron_age"] is None for row in result["controls"])
    ages = [row for row in result["controls"] if row["kind"] == "Radiocarbon"]
    assert (min(row["age"] for row in ages), max(row["age"] for row in ages)) == (
        1645,
        6200,
    )
    assert (min(row["younger"] for row in ages), max(row["older"] for row in ages)) == (
        1395,
        6450,
    )
    lead = next(row for row in result["controls"] if row["kind"] == "Lead-210")
    assert (lead["age"], lead["younger"], lead["older"], lead["source_depth"]) == (
        5,
        0,
        10,
        100,
    )
    assert "Ageröds mosse" in result["chronology"]["notes"]
    assert "Krageholmssjön" in result["chronology"]["notes"]
    assert result["prepared_sample_age_bounds_present"] is False
    assert result["per_control_donor_proxy_correspondence"] == "not_established"
    assert (
        result["withheld_tie_comparison"]
        == "not_evaluated_source_model_not_identifiable"
    )


@pytest.mark.parametrize("changed", tuple(SOURCES))
def test_changed_input_refuses(tmp_path: Path, changed: str) -> None:
    for name in SOURCES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name == changed:
            target.write_bytes((ROOT / name).read_bytes() + b" ")
        else:
            shutil.copyfile(ROOT / name, target)
    with pytest.raises(ValueError, match="Source identity differs"):
        inspect(tmp_path)
