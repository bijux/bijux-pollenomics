"""Disjoint native chronology and refusal of SEAD site display envelopes."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.models import (
    LakeEvidenceCandidate,
    _PointEvidence,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _attach_temporal_context,
    _context_point_has_numeric_interval,
    _context_point_overlaps_any_human,
    _human_context_overlap_ratio,
    _time_aware_ratio,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.sources.sead.evidence.review import interval_sets
from bijux_pollenomics.collection.sources.sead.evidence.review.interval_sets import (
    build_sead_interval_set_review,
    coalesce_intervals,
)

ROOT = next(
    parent
    for parent in Path(__file__).parents
    if (parent / "configs/pytest.ini").is_file()
)


def _point(layer_key: str, start: int, end: int) -> ContextPointRecord:
    return ContextPointRecord(
        source="SEAD",
        layer_key=layer_key,
        layer_label="SEAD",
        category="Chronology",
        country="Sweden",
        record_id="3840",
        name="SEAD site",
        latitude=59,
        longitude=18,
        geometry_type="Point",
        subtitle="Chronology",
        description="SEAD chronology",
        source_url="",
        record_count=1,
        popup_rows=(),
        time_start_bp=start,
        time_end_bp=end,
        time_mean_bp=(start + end) // 2,
        temporal_semantics={
            "comparability_posture": "numeric_interval",
            "time_start_bp": start,
            "time_end_bp": end,
        },
    )


def _candidate() -> LakeEvidenceCandidate:
    return LakeEvidenceCandidate(
        lake_name="Lake",
        lake_label="Lake",
        lake_token="lake",
        name_key="lake",
        latitude=59,
        longitude=18,
        basin_posture="known",
        direct_pollen_source_count=0,
        direct_pollen_record_count=0,
        time_aware_direct_pollen_records=0,
        pollen_sources=(),
        supporting_pollen_names=(),
        supporting_source_records=(),
        supporting_source_points=(),
        representative_source_record="",
        representative_source_layer_key="",
        representative_source_name="",
        representative_source_url="",
        coordinate_resolution_method="known",
        duplicate_name_count=0,
        coordinate_spread_km=0,
        ambiguity_flags=(),
        ambiguity_note="",
        direct_pollen_signal=0,
    )


def test_closed_interval_union_retains_real_gap() -> None:
    assert coalesce_intervals([(105, 107), (82, 83)]) == [(82, 83), (105, 107)]
    assert coalesce_intervals([(82, 83), (84, 90)]) == [(82, 90)]


@pytest.mark.parametrize(
    "intervals",
    [
        [(True, 2)],
        [(False, 2)],
        [(1.0, 2)],
        [(1.5, 2.5)],
        [(float("nan"), 2)],
        [(-1, 2)],
        [(3, 2)],
        [(1, 2), ("invalid", 3)],
    ],
)
def test_coalescing_refuses_noninteger_or_invalid_years(intervals: Any) -> None:
    with pytest.raises(ValueError, match="invalid BP bounds"):
        coalesce_intervals(intervals)


def _synthetic_record_documents() -> dict[str, dict[str, Any]]:
    """One matched claim, independent of the retained scientific sources."""
    claim = {
        "chronology_claim_id": "claim",
        "chronology_eligibility": "eligible",
        "site_uuid": "site-uuid",
        "source_site_id": "site",
        "claim_type": "dating_range",
        "source_native_record_id": "1",
        "younger_bp": 1,
        "older_bp": 2,
    }
    semantics = {
        "evidence_class": "sead_dating_range",
        "source_family": "sead",
        "precision_posture": "linked_record_interval",
        "time_start_bp": 1,
        "time_end_bp": 2,
        "chronology_claim_ids": ["claim"],
        "source_record_ids": [1],
        "source_record_count": 1,
    }
    return {
        "chronology_claims.json": {
            "source_build_id": "synthetic",
            "partitioned_fields": {
                "claims": {
                    "parts": [
                        {"path": "part.json", "sha256": "synthetic", "row_count": 1}
                    ]
                }
            },
        },
        "part.json": {"claims": [claim]},
        "nordic_temporal_evidence.geojson": {
            "features": [
                {
                    "properties": {
                        "source": "SEAD",
                        "layer_key": "sead-temporal-evidence",
                        "site_uuid": "site-uuid",
                        "temporal_semantics": semantics,
                        "time_start_bp": 1,
                        "time_end_bp": 2,
                        "record_count": 1,
                    }
                }
            ]
        },
        "nordic_environmental_sites.geojson": {
            "features": [
                {
                    "properties": {
                        "source": "SEAD",
                        "layer_key": "sead-sites",
                        "site_uuid": "site-uuid",
                        "record_id": "site",
                        "time_start_bp": 1,
                        "time_end_bp": 2,
                    }
                }
            ]
        },
    }


def _install_synthetic_documents(
    monkeypatch: pytest.MonkeyPatch, documents: dict[str, dict[str, Any]]
) -> None:
    monkeypatch.setattr(interval_sets, "EXPECTED_CLAIM_COUNT", 1)
    monkeypatch.setattr(interval_sets, "EXPECTED_TEMPORAL_FEATURES", 1)
    monkeypatch.setattr(interval_sets, "EXPECTED_SITE_FEATURES", 1)
    monkeypatch.setattr(
        interval_sets,
        "_document",
        lambda path, *_args: (documents[path.name], "synthetic"),
    )
    monkeypatch.setattr(
        interval_sets,
        "build_sead_chronology_age_review",
        lambda _root: (
            {"input_hashes": {}},
            [{"chronology_claim_id": "claim", "chronology_eligibility": "eligible"}],
        ),
    )


@pytest.mark.parametrize(
    ("owner", "field", "value"),
    [
        ("record", "time_start_bp", True),
        ("record", "time_end_bp", 2.0),
        ("semantics", "time_start_bp", True),
        ("semantics", "time_start_bp", 1.0),
        ("record", "record_count", True),
        ("semantics", "source_record_count", True),
        ("claim", "younger_bp", True),
        ("claim", "older_bp", 2.0),
        ("display", "time_start_bp", True),
    ],
)
def test_source_review_refuses_equal_but_noninteger_metadata(
    monkeypatch: pytest.MonkeyPatch, owner: str, field: str, value: Any
) -> None:
    documents = _synthetic_record_documents()
    record = documents["nordic_temporal_evidence.geojson"]["features"][0]["properties"]
    display = documents["nordic_environmental_sites.geojson"]["features"][0][
        "properties"
    ]
    selected = {
        "record": record,
        "semantics": record["temporal_semantics"],
        "claim": documents["part.json"]["claims"][0],
        "display": display,
    }[owner]
    selected[field] = value
    _install_synthetic_documents(monkeypatch, documents)
    with pytest.raises(
        ValueError, match="invalid BP types|interval identity changed|not owned"
    ):
        build_sead_interval_set_review(Path("/synthetic"))


def test_source_review_accepts_integer_and_missing_display_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    documents = _synthetic_record_documents()
    _install_synthetic_documents(monkeypatch, documents)
    report, rows = build_sead_interval_set_review(Path("/synthetic"))
    assert json.loads(str(rows[0]["phases_json"])) == [[1, 2]]
    assert report["denominators"]["sites_with_display_envelope"] == 1
    display = documents["nordic_environmental_sites.geojson"]["features"][0][
        "properties"
    ]
    display["time_start_bp"] = display["time_end_bp"] = None
    report, rows = build_sead_interval_set_review(Path("/synthetic"))
    assert json.loads(str(rows[0]["phases_json"])) == [[1, 2]]
    assert report["denominators"]["sites_with_display_envelope"] == 0


def test_actual_pinned_site_retains_disjoint_phases_and_all_claims() -> None:
    report, rows = build_sead_interval_set_review(ROOT / "data")
    retained = ROOT / "docs/report/source-relations/sead/interval-sets"
    retained_report = json.loads((retained / "report.json").read_bytes())
    retained_report.pop("site_review_csv")
    assert json.loads(json.dumps(report)) == retained_report
    with (retained / "sites.csv").open(newline="") as stream:
        retained_rows = list(csv.DictReader(stream))
    assert retained_rows == [
        {key: "" if value is None else str(value) for key, value in row.items()}
        for row in rows
    ]
    denominators = report["denominators"]
    assert denominators["native_reviewed_claims"] == 25_109
    assert denominators["eligible_record_claims"] == 13_170
    assert denominators["refused_or_contextual_claims_excluded"] == 11_939
    assert denominators["exported_record_intervals"] == 7_244
    assert denominators["exported_sites"] == len(rows) == 2_069
    assert denominators["sites_with_record_intervals"] == 370
    site = next(row for row in rows if row["source_site_id"] == "3840")
    assert (site["display_start_bp"], site["display_end_bp"]) == (82, 107)
    assert json.loads(str(site["phases_json"])) == [[82, 83], [105, 107]]
    assert json.loads(str(site["gaps_json"])) == [[84, 104]]
    assert site["eligible_claim_count"] == 79
    assert site["record_interval_count"] == 11
    gold = next(
        example
        for example in report["gold_disjoint_sites"]
        if example["source_site_id"] == "3840"
    )
    assert len(gold["native_claims"]) == 79
    assert {
        (claim["younger_bp"], claim["older_bp"]) for claim in gold["native_claims"]
    } == {(82, 82), (83, 83), (105, 105), (106, 106), (107, 107)}
    assert (
        report["analytic_posture"]["site_display_envelope_is_analytic_interval"]
        is False
    )


def test_site_envelope_cannot_create_false_gap_overlap_or_lake_anchor() -> None:
    site = _point("sead-sites", 82, 107)
    record = _point("sead-temporal-evidence", 82, 83)
    human_in_gap = _PointEvidence(
        latitude=59, longitude=18, time_start_bp=90, time_end_bp=90
    )
    assert not _context_point_has_numeric_interval(site)
    assert _context_point_has_numeric_interval(record)
    assert _time_aware_ratio((site,)) == 0
    assert _human_context_overlap_ratio((site,), (human_in_gap,)) == 0
    assert not _context_point_overlaps_any_human(record, (human_in_gap,))
    candidate = _attach_temporal_context(
        (_candidate(),),
        pollen_points=(),
        human_points=(),
        animal_points=(),
        sead_points=(site,),
    )[0]
    assert candidate.temporal_context_points == ()
