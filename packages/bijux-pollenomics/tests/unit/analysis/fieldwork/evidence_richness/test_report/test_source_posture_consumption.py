"""Source posture survives its methodology and human-readable consumers."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.methodology import (
    _build_context_temporal_coverage_summary,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.methodology import (
    _render_source_temporal_coverage,
)
from bijux_pollenomics.collection.catalog.spatiotemporal import (
    build_source_spatiotemporal_posture_payload,
)


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.mark.parametrize("kind", ["missing", "empty", "partial", "invalid"])
def test_landclim_posture_survives_registry_methodology_and_rendering(
    tmp_path: Path, kind: str
) -> None:
    path = tmp_path / "landclim/normalized/nordic_pollen_site_sequences.geojson"
    if kind != "missing":
        properties = (
            {"time_start_bp": True} if kind == "invalid" else {"time_start_bp": 1}
        )
        features = (
            [] if kind == "empty" else [{"type": "Feature", "properties": properties}]
        )
        _write(path, {"type": "FeatureCollection", "features": features})
    if kind == "empty":
        for name in (
            "nordic_reveals_temporal_grid_cells.geojson",
            "nordic_reveals_grid_cells.geojson",
        ):
            _write(path.parent / name, {"type": "FeatureCollection", "features": []})
    payload = build_source_spatiotemporal_posture_payload(tmp_path)
    row = next(r for r in payload["rows"] if r["source_key"] == "landclim")
    _write(tmp_path / "source_spatiotemporal_posture_registry.json", payload)
    coverage = _build_context_temporal_coverage_summary(
        (), context_root=tmp_path, sead_points=()
    )
    actual = coverage["landclim_pollen"]
    assert (
        actual["source_posture"]["source_document_status"]
        == row["source_document_status"]
    )
    assert (
        actual["source_posture"]["temporal_dispositions"]
        == row["temporal_dispositions"]
    )
    assert actual["source_posture"]["refusal_reasons"] == list(row["refusal_reasons"])
    assert actual["record_count"] == 0
    assert actual["capture_posture"] != "numeric_site_sequence_intervals"
    rendered = _render_source_temporal_coverage(
        SimpleNamespace(methodology={"source_temporal_coverage": coverage})
    )
    assert "source posture" in rendered
    if kind == "missing":
        assert "refused" in rendered and "site_sequences_missing" in rendered
        assert "no checked-in records" not in rendered
    if kind == "empty":
        assert "governing-source feature population is empty" in rendered
    if kind in {"partial", "invalid"}:
        assert f"1 {kind}" in rendered


@pytest.mark.parametrize(
    "value,status",
    [
        (True, "invalid"),
        (1.75, "invalid"),
        ("bad", "invalid"),
        (None, "unavailable"),
        (0, "available"),
    ],
)
def test_temporal_review_counts_reach_methodology_without_coercion(
    tmp_path: Path, value: object, status: str
) -> None:
    _write(
        tmp_path / "neotoma/review/temporal_review.json",
        {"coverage_summary": {"site_count_with_compact_chronology_rows": value}},
    )
    coverage = _build_context_temporal_coverage_summary(
        (), context_root=tmp_path, sead_points=()
    )
    actual = coverage["neotoma_pollen"]
    assert actual["compact_chronology_row_record_count"] == (
        0 if status == "available" else None
    )
    assert (
        actual["temporal_review_count_status"]["compact_chronology_row_record_count"]
        == status
    )


@pytest.mark.parametrize("content", ["{", "[]"])
def test_malformed_review_is_reported_without_aborting_presentation(
    tmp_path: Path, content: str
) -> None:
    path = tmp_path / "sead/review/temporal_review.json"
    path.parent.mkdir(parents=True)
    path.write_text(content)
    coverage = _build_context_temporal_coverage_summary(
        (), context_root=tmp_path, sead_points=()
    )
    assert coverage["sead_archaeology"]["temporal_review_document_status"] == "invalid"
    assert coverage["sead_archaeology"]["site_inventory_only_record_count"] is None


@pytest.mark.parametrize(
    "content,status",
    [
        ("{", "invalid"),
        ("[]", "invalid"),
        ('{"rows":[]}', "empty"),
        ('{"rows":[null]}', "invalid"),
        ('{"rows":[{"source_key":"landclim"},{"source_key":"landclim"}]}', "invalid"),
    ],
)
def test_posture_registry_status_reaches_presentation(
    tmp_path: Path, content: str, status: str
) -> None:
    (tmp_path / "source_spatiotemporal_posture_registry.json").write_text(content)
    coverage = _build_context_temporal_coverage_summary(
        (), context_root=tmp_path, sead_points=()
    )
    posture = coverage["landclim_pollen"]["source_posture"]
    assert posture["source_document_status"]["registry"] == status
    rendered = _render_source_temporal_coverage(
        SimpleNamespace(methodology={"source_temporal_coverage": coverage})
    )
    assert f"registry_{status}" in rendered
    assert "no checked-in records" not in rendered


@pytest.mark.parametrize(
    "field,value",
    [
        ("availability_status", True),
        ("availability_status", "invented"),
        ("refusal_reasons", "site_sequences_missing"),
        ("refusal_reasons", ["site_sequences_missing"]),
        ("temporal_dispositions", {"point": True}),
        ("temporal_dispositions", {"point": "2"}),
        ("source_document_status", {"site_sequences": True}),
        ("source_document_status", {"site_sequences": "missing"}),
        ("record_count", 1.5),
    ],
)
def test_malformed_optional_posture_never_renders_available(
    tmp_path: Path, field: str, value: object
) -> None:
    row = {"source_key": "landclim", "availability_status": "available", field: value}
    _write(tmp_path / "source_spatiotemporal_posture_registry.json", {"rows": [row]})
    coverage = _build_context_temporal_coverage_summary(
        (), context_root=tmp_path, sead_points=()
    )
    posture = coverage["landclim_pollen"]["source_posture"]
    assert posture["availability_status"] == "refused"
    assert posture["refusal_reasons"]
    rendered = _render_source_temporal_coverage(
        SimpleNamespace(methodology={"source_temporal_coverage": coverage})
    )
    assert "source posture refused" in rendered
    assert "source posture available" not in rendered
