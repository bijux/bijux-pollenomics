"""Keep source identities, losses and synthetic support controls distinct."""

import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.landscape_history.landclim import aggregation
from bijux_pollenomics_dev.source_completion.land_use import (
    comparison,
    native_window_support,
)


def test_actual_source_frame_retains_unavailable_model_rows() -> None:
    root = Path(__file__).resolve().parents[5]
    result = comparison.build(root)
    assert result["coverage"] == {
        "requests": 650,
        "pollen_numeric_label_candidates": 400,
        "native_complete_pixel_year_candidates": 208,
        "native_missing_pixel_year_candidates": 192,
        "matched_multi_source_rows": 0,
    }
    bad = next(
        r for r in result["rows"] if (r["grid_id"], r["younger_bp"]) == ("1336", 350)
    )
    assert bad["pollen_status"] == "invalid" and bad["modeled_OL_percent"] == ""
    assert all(r["cross_source_difference"] is None for r in result["rows"])
    partial = next(
        r for r in result["rows"] if (r["grid_id"], r["younger_bp"]) == ("779", 7700)
    )
    assert partial["native_missing_pixel_years"] == 17157
    assert {"kk10_partial_labels", "kk10_missing_pixel_years"} <= set(
        partial["reasons"]
    )
    absent = next(
        r for r in result["rows"] if (r["grid_id"], r["younger_bp"]) == ("779", 0)
    )
    assert "kk10_no_labels" in absent["reasons"]
    assert "kk10_missing_pixel_years" not in absent["reasons"]
    pair = result["pollen_only_pair"]
    assert len(pair["grid_ids"]) == len(pair["lost_grid_ids"]) == 25
    assert pair["area_weighted_change_pp"] == pytest.approx(8.676092109780543)
    assert pair["matched_model_change_pp"] is None
    assert result["long_series"]["only_long"] == ["932"]
    assert result["long_series"]["only_recent"] == ["1128"]
    assert len(list(ET.fromstring(comparison.render_svg(pair["pairs"])))) > 25
    expected = (
        root
        / "reports/science/swedish-landscape-history/land-use-comparison/comparison.json"
    )
    assert result == json.loads(expected.read_bytes())
    assert (
        comparison.render_csv(pair["pairs"])
        == (expected.parent / "pollen-pairs.csv").read_text()
    )
    assert (
        comparison.render_svg(pair["pairs"])
        == (expected.parent / "pollen-pairs.svg").read_text()
    )


def test_support_refusals_are_not_equal_count_substitutions() -> None:
    assert (
        comparison.support_decision(
            left_window=(0, 100),
            right_window=(0, 100),
            left_mask="a",
            right_mask="a",
            available=False,
        )
        == "unavailable_match"
    )
    assert (
        comparison.support_decision(
            left_window=(0, 100),
            right_window=(0, 200),
            left_mask="a",
            right_mask="a",
            available=True,
        )
        == "different_time_support"
    )
    assert (
        comparison.support_decision(
            left_window=(0, 100),
            right_window=(0, 100),
            left_mask="a",
            right_mask="b",
            available=True,
        )
        == "different_spatial_support"
    )
    assert (
        comparison.support_decision(
            left_window=(0, 100),
            right_window=(0, 100),
            left_mask="a",
            right_mask="a",
            available=True,
        )
        == "declared_support_labels_match_unverified"
    )
    with pytest.raises(ValueError, match="identities"):
        comparison.require_identical_keys({"932", "1"}, {"1128", "1"})


def test_joint_directions_keep_ties_missing_and_unique_area() -> None:
    forward = comparison.direction((1.0, -1.0, 2.0))
    reverse = comparison.direction((-1.0, 1.0, -2.0))
    assert forward == ("increase", "decrease", "increase")
    assert reverse == ("decrease", "increase", "decrease")
    assert comparison.direction((0.0, None, -1.0)) == ("tie", "missing", "decrease")
    assert comparison.direction(("unresolved", None, 1.0)) == (
        "unresolved",
        "missing",
        "increase",
    )
    assert comparison.direction(("unresolved", None, -1.0)) == (
        "unresolved",
        "missing",
        "decrease",
    )
    assert comparison.transition_areas([("g", 10.0, ("unresolved", None, 1.0))]) == {
        ("unresolved", "missing", "increase"): 10.0
    }
    assert comparison.transition_areas([("g", 10.0, (1.0, -1.0, 2.0))]) == {
        forward: 10.0
    }
    with pytest.raises(ValueError, match="identity"):
        comparison.transition_areas(
            [("g", 10.0, (1.0, -1.0, 2.0)), ("g", 10.0, (1.0, -1.0, 2.0))]
        )


def test_foreign_area_weight_owner_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    monkeypatch.setattr(
        aggregation, "__file__", str(root / "artifacts/foreign-aggregation.py")
    )
    with pytest.raises(ValueError, match="area-weight owner"):
        comparison.build(root)


def test_changed_native_grid_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    original_hash = native_window_support._hash

    def changed_grid(path: Path) -> str:
        if path.name == "nordic_reveals_temporal_grid_cells.geojson":
            return "changed-grid"
        return original_hash(path)

    monkeypatch.setattr(native_window_support, "_hash", changed_grid)
    with pytest.raises(ValueError, match="Native scan input changed"):
        comparison.build(root)
