"""Verify retained native-grid balances and unqualified geographic support."""

from collections import Counter
from fractions import Fraction
from pathlib import Path

import pytest

pytest.importorskip("shapely")
pytest.importorskip("pyproj")
pytest.importorskip("numpy")

from bijux_pollenomics_dev.landscape_history.landclim import (  # noqa: E402
    spatial_source_support,
    spatial_support,
)


def test_native_source_and_administrative_overlap_are_balanced() -> None:
    root = Path(__file__).resolve().parents[5]
    result = spatial_source_support.build(root)
    rows = result["rows"]
    assert len(rows) == 78
    assert all(row["pixel_count"] == 144 for row in rows)
    assert Counter(row["point_label_bp"] for row in rows) == {
        100: 26,
        4050: 26,
        8000: 26,
    }
    for bp in (100, 4050, 8000):
        slab = [row for row in rows if row["point_label_bp"] == bp]
        assert sum(row["missing_pixel_count"] == 0 for row in slab) == 14
        assert sum(row["missing_pixel_count"] > 0 for row in slab) == 12
        for row in slab:
            assert row["observed_area_m2"] + row["missing_area_m2"] == pytest.approx(
                row["whole_area_m2"], rel=1e-12
            )
            assert row["administrative_observed_area_m2"] + row[
                "administrative_missing_area_m2"
            ] == pytest.approx(row["administrative_area_m2"], rel=1e-12)
            assert (
                abs(row["administrative_geometry_residual_m2"])
                < row["whole_area_m2"] * 1e-6
            )
            if row["missing_pixel_count"]:
                assert row["area_weighted_fraction"] is None
    assert any("datum" in limit for limit in result["limits"])
    border = next(
        row for row in rows if row["grid_id"] == "1434" and row["point_label_bp"] == 100
    )
    coast = next(
        row for row in rows if row["grid_id"] == "779" and row["point_label_bp"] == 100
    )
    assert border["boundary_pixel_examples"] and coast["boundary_pixel_examples"]
    assert "unavailable" in coast["terrestrial_intersection"]


def test_no_overlap_and_foreign_owner_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        spatial_source_support._fraction_range([Fraction(1, 2)], [1.0], [0.0]) is None
    )
    root = Path(__file__).resolve().parents[5]
    monkeypatch.setattr(
        spatial_support, "__file__", str(root / "artifacts/foreign-spatial-owner.py")
    )
    with pytest.raises(ValueError, match="owner differs"):
        spatial_source_support.build(root)
