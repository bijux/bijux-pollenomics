"""Temporal support dispositions distinguish bounded and incomplete evidence."""

import pytest

from bijux_pollenomics.collection.catalog.spatiotemporal.records import (
    _temporal_observation_posture,
)


@pytest.mark.parametrize(
    ("properties", "expected"),
    [
        ({"time_start_bp": 0, "time_end_bp": 100}, "interval"),
        ({"time_start_bp": 0, "time_end_bp": 0}, "point"),
        ({"time_start_bp": 20}, "partial"),
        ({"time_mean_bp": 20}, "partial"),
        ({}, "unknown"),
        ({"time_start_bp": True, "time_end_bp": 20}, "invalid"),
        ({"time_start_bp": 0, "time_end_bp": float("nan")}, "invalid"),
        ({"time_start_bp": 100, "time_end_bp": 0}, "invalid"),
    ],
)
def test_temporal_support_posture(properties, expected) -> None:
    assert _temporal_observation_posture({"properties": properties}) == expected


def test_document_status_distinguishes_missing_invalid_and_empty(tmp_path) -> None:
    import json

    from bijux_pollenomics.collection.catalog.spatiotemporal.records import (
        _read_document,
    )

    path = tmp_path / "source.json"
    assert _read_document(path, geojson=True).status == "missing"
    path.write_text("{")
    assert _read_document(path, geojson=True).status == "invalid"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    assert _read_document(path, geojson=True).status == "empty"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [{}]}))
    assert _read_document(path, geojson=True).status == "available"


def test_landclim_consumer_reports_partial_invalid_and_missing_sources(
    tmp_path,
) -> None:
    import json

    from bijux_pollenomics.collection.catalog.spatiotemporal.pollen_sources import (
        _build_landclim_row,
    )

    path = tmp_path / "landclim/normalized/nordic_pollen_site_sequences.geojson"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {"properties": {"time_start_bp": 0, "time_end_bp": 10}},
                    {"properties": {"time_start_bp": 1, "time_end_bp": 1}},
                    {"properties": {"time_start_bp": 1}},
                    {"properties": {}},
                    {"properties": {"time_start_bp": True, "time_end_bp": 1}},
                    None,
                ],
            }
        )
    )
    row = _build_landclim_row(tmp_path)
    assert row.numeric_interval_record_count == 2
    assert row.temporal_dispositions == {
        "interval": 1,
        "point": 1,
        "partial": 1,
        "unknown": 1,
        "invalid": 2,
    }
    assert row.source_document_status == {
        "site_sequences": "available",
        "temporal_grid": "missing",
        "grid": "missing",
    }
    assert "invalid_temporal_record" in row.refusal_reasons
    assert row.detail_metrics["grid_cell_count"] is None


def test_invalid_review_counts_remain_unknown_in_consumers(tmp_path) -> None:
    import json

    from bijux_pollenomics.collection.catalog.spatiotemporal.archaeology_sources import (
        _build_sead_row,
    )
    from bijux_pollenomics.collection.catalog.spatiotemporal.pollen_sources import (
        _build_neotoma_row,
    )

    for source in ("sead", "neotoma"):
        normalized = tmp_path / source / "normalized"
        review = tmp_path / source / "review"
        normalized.mkdir(parents=True)
        review.mkdir(parents=True)
        name = (
            "nordic_environmental_sites.geojson"
            if source == "sead"
            else "nordic_pollen_sites.geojson"
        )
        (normalized / name).write_text(
            json.dumps({"type": "FeatureCollection", "features": []})
        )
        (review / "temporal_review.json").write_text(
            json.dumps(
                {
                    "inventory_summary": {
                        "unresolved_site_count": True,
                        "chronology_record_count": 1.5,
                        "relative_period_row_count": 0,
                    },
                    "coverage_summary": {"compact_numeric_site_interval_count": True},
                }
            )
        )
    sead = _build_sead_row(tmp_path)
    neotoma = _build_neotoma_row(tmp_path)
    assert sead.detail_metrics["unresolved_site_count"] is None
    assert sead.detail_metrics["captured_chronology_record_count"] is None
    assert "invalid_or_missing_review_count" in sead.refusal_reasons
    assert neotoma.numeric_interval_record_count == 0
    assert "invalid_or_missing_review_count" in neotoma.refusal_reasons


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, 0),
        ("12", 12),
        (None, None),
        (True, None),
        (1.5, None),
        (-1, None),
        ("-1", None),
        (" ", None),
    ],
)
def test_count_evidence_is_exact_and_nonnegative(value, expected) -> None:
    from bijux_pollenomics.collection.catalog.spatiotemporal.records import _int

    assert _int(value) == expected


def test_sead_counts_only_bounded_features_and_reports_invalid_count(tmp_path) -> None:
    import json

    from bijux_pollenomics.collection.catalog.spatiotemporal.archaeology_sources import (
        _build_sead_row,
    )

    root = tmp_path / "sead" / "normalized"
    root.mkdir(parents=True)
    (root / "nordic_environmental_sites.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": []})
    )
    (root / "nordic_temporal_evidence.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "properties": {
                            "time_start_bp": 0,
                            "time_end_bp": 0,
                            "record_count": 2,
                        }
                    },
                    {
                        "properties": {
                            "time_start_bp": 1,
                            "time_end_bp": 2,
                            "record_count": True,
                        }
                    },
                    {"properties": {"time_start_bp": 1, "record_count": 9}},
                    None,
                ],
            }
        )
    )
    row = _build_sead_row(tmp_path)
    assert row.numeric_interval_record_count == 2
    assert row.detail_metrics["mapped_chronology_record_count"] is None
    assert row.temporal_dispositions == {
        "point": 1,
        "interval": 1,
        "partial": 1,
        "invalid": 1,
    }
    assert row.source_rejected_features["temporal"] == 1
    assert "invalid_or_missing_record_count" in row.refusal_reasons
    assert "invalid_temporal_record" in row.refusal_reasons


def test_registry_consumer_preserves_refusal_and_partial_support(tmp_path) -> None:
    import json

    from bijux_pollenomics.collection.catalog.spatiotemporal import (
        build_source_spatiotemporal_posture_payload,
    )

    path = tmp_path / "landclim/normalized/nordic_pollen_site_sequences.geojson"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {"properties": {"time_start_bp": 1}},
                    {"properties": {"time_start_bp": 0, "time_end_bp": 2}},
                ],
            }
        )
    )
    rows = build_source_spatiotemporal_posture_payload(tmp_path)["rows"]
    landclim = next(row for row in rows if row["source_key"] == "landclim")
    assert landclim["temporal_dispositions"] == {"partial": 1, "interval": 1}
    assert landclim["numeric_interval_record_count"] == 1
    assert landclim["source_document_status"]["temporal_grid"] == "missing"
    assert landclim["availability_status"] == "available_with_limitations"


def test_neotoma_registry_does_not_transfer_counts_between_populations(
    tmp_path,
) -> None:
    import json

    from bijux_pollenomics.collection.catalog.spatiotemporal.pollen_sources import (
        _build_neotoma_row,
    )

    normalized = tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson"
    review = tmp_path / "neotoma/review/temporal_review.json"
    normalized.parent.mkdir(parents=True)
    review.parent.mkdir(parents=True)
    feature = {"properties": {"record_id": "12", "time_start_bp": 0, "time_end_bp": 12}}
    normalized.write_text(
        json.dumps({"type": "FeatureCollection", "features": [feature]})
    )
    coverage = {
        "site_count_with_source_bp_labelled_context": 1,
        "site_count_without_source_bp_labelled_context": 0,
        "site_count_with_calendar_comparable_bp_system_context": 1,
        "site_count_with_compact_chronology_rows": 0,
        "site_count_without_age_range_context": 0,
        "compact_numeric_site_interval_count": 3,
    }
    rows = [{"projection_status": "governed_country_projection", "site_id": "12"}]

    def project():
        review.write_text(
            json.dumps(
                {
                    "governed_country_projected_site_count": 1,
                    "coverage_summary": coverage,
                    "rows": rows,
                }
            )
        )
        return _build_neotoma_row(tmp_path)

    row = project()
    assert row.record_count == row.numeric_interval_record_count == 1
    assert "review_interval_count_mismatch" in row.refusal_reasons
    assert row.detail_metrics["review_numeric_interval_record_count"] == 3

    coverage["compact_numeric_site_interval_count"] = 1
    assert project().refusal_reasons == ()
    rows[0]["site_id"] = "13"
    row = project()
    assert row.numeric_interval_record_count == 1
    assert "review_site_roster_mismatch" in row.refusal_reasons
    assert row.detail_metrics["site_count_with_source_bp_labelled_context"] is None

    feature["properties"]["time_end_bp"] = None
    normalized.write_text(
        json.dumps({"type": "FeatureCollection", "features": [feature]})
    )
    row = project()
    assert row.numeric_interval_record_count == 0
    assert row.temporal_dispositions == {"partial": 1}
