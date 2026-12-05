"""Marquer site outputs preserve source-level chronology uncertainty."""

from __future__ import annotations

import csv
import json
from pathlib import Path


def test_marquer_site_surfaces_do_not_inherit_grid_chronology() -> None:
    root = Path(__file__).resolve().parents[8] / "data/landclim"
    with (root / "normalized/nordic_pollen_site_sequences.csv").open(
        newline=""
    ) as handle:
        csv_rows = {row["record_id"]: row for row in csv.DictReader(handle)}
    geojson = json.loads(
        (root / "normalized/nordic_pollen_site_sequences.geojson").read_text()
    )
    geo_rows = {
        feature["properties"]["record_id"]: feature["properties"]
        for feature in geojson["features"]
    }
    assert csv_rows.keys() == geo_rows.keys()
    marquer = [record_id for record_id in csv_rows if record_id.startswith("900966:")]
    assert len(marquer) == 54
    for record_id in marquer:
        row, feature = csv_rows[record_id], geo_rows[record_id]
        assert [
            row[field]
            for field in ("time_start_bp", "time_end_bp", "time_mean_bp", "time_label")
        ] == ["", "", "", ""]
        assert [
            feature[field]
            for field in ("time_start_bp", "time_end_bp", "time_mean_bp", "time_label")
        ] == [None, None, None, ""]
        assert row["record_count"] == "1" and feature["record_count"] == 1
        semantics = json.loads(row["temporal_semantics_json"])
        assert semantics == feature["temporal_semantics"]
        assert semantics["comparability_posture"] == "unresolved"
        assert semantics["evidence_class"] == "pollen_site_sequence_coverage"
        popup = dict(json.loads(row["popup_rows_json"]))
        assert popup["Sequence chronology"] == "Not reported in site metadata"
        assert "Time windows" not in popup
        assert popup == {item["label"]: item["value"] for item in feature["popup_rows"]}
    review = json.loads((root / "review/spatiotemporal_review.json").read_text())
    summary = json.loads((root / "normalized/landclim_summary.json").read_text())
    marquer_review = next(
        row for row in review["rows"] if row["dataset_id"] == "900966"
    )
    assert (
        marquer_review["numeric_site_interval_count"],
        marquer_review["unresolved_site_interval_count"],
    ) == (0, 54)
    assert (
        marquer_review["temporal_posture"]
        == "contextual_sites_and_modeled_grid_windows"
    )
    assert (
        review["numeric_site_interval_count"]
        == summary["numeric_site_interval_count"]
        == 314
    )
