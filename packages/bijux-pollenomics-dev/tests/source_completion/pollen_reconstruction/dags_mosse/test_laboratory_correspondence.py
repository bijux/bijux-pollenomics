"""Preserve laboratory IDs apart from matched raw ages and modeled depths."""

import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.dags_mosse.laboratory_correspondence import (
    candidates,
    inspect,
)

ROOT = Path(__file__).resolve().parents[6]


def test_lab_identity_is_not_inferred_from_numeric_age() -> None:
    rows: list[dict[str, Any]] = [
        {
            "chroncontrolid": 1,
            "depth": 547.5,
            "geochron": {
                "labnumber": None,
                "agetype": "Radiocarbon years BP",
                "geochronage": 6970,
                "geochronerrorolder": 70,
                "geochronerroryounger": 70,
            },
        }
    ]
    result = candidates(rows, "Lu-2108", 6970, 70)
    assert result == {
        "lab_id_matches": [],
        "raw_age_error_candidates": [{"control_id": 1, "depth_cm": 547.5}],
    }
    rows[0]["geochron"]["agetype"] = "Calibrated radiocarbon years BP"
    assert candidates(rows, "Lu-2108", 6970, 70)["raw_age_error_candidates"] == []
    rows[0]["geochron"]["labnumber"] = "Lu-2108"
    assert candidates(rows, "Lu-2108", 6970, 70)["lab_id_matches"] == [1]


def test_retained_snapshot() -> None:
    path = Path(
        os.environ.get(
            "BIJUX_NEOTOMA_DATASET_SNAPSHOT",
            str(
                ROOT / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-001.json"
            ),
        )
    )
    if not path.is_file():
        pytest.skip("retained Neotoma download snapshot unavailable")
    result = inspect(path)
    assert result["unit_default_reference"] == 30604
    assert result["compared_chronology"] == 30605
    assert result["default_flags"] == {30604: True, 30605: True}
    assert result["reference_control_count"] == 3
    reference = result["reference_controls"]
    assert reference["control_types"] == [
        "Core top",
        "Biostratigraphic, pollen",
        "Biostratigraphic, pollen",
    ]
    assert reference["null_lab_numbers"] == reference["null_geochron_ages"] == 3
    assert all(
        not row["lab_id_matches"] and not row["raw_age_error_candidates"]
        for row in reference["assays"].values()
    )
    assert result["control_count"] == result["null_lab_numbers"] == 21
    assert all(not row["lab_id_matches"] for row in result["assays"].values())
    assert result["assays"]["Lu-2106"]["raw_age_error_candidates"] == []
    assert result["assays"]["Lu-2107"]["raw_age_error_candidates"] == []
    assert result["assays"]["Lu-2108"]["raw_age_error_candidates"] == [
        {"control_id": 96590, "depth_cm": 547.5}
    ]


def test_changed_snapshot_refuses_before_interpretation(tmp_path: Path) -> None:
    path = tmp_path / "changed.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="snapshot identity differs"):
        inspect(path)
