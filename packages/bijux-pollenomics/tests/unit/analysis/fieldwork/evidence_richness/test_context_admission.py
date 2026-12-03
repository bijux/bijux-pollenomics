"""Context cardinality and chronology admission in fieldwork analysis."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.methodology import (
    _temporal_coverage_summary,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _context_point_evidence,
    _context_point_has_numeric_interval,
    _extract_animal_points,
    _extract_human_points,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.methodology import (
    _render_source_temporal_coverage,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    ContextOccurrenceSupport,
)

from ..ranking_examples import _locality


def _point(
    *,
    record_count: int,
    temporal_semantics: dict[str, object] | None,
) -> ContextPointRecord:
    return ContextPointRecord(
        source="Source",
        layer_key="context",
        layer_label="Context",
        category="Context",
        country="Sweden",
        record_id="context-1",
        name="Context one",
        latitude=59,
        longitude=18,
        geometry_type="Point",
        subtitle="Context",
        description="Context record",
        source_url="",
        record_count=record_count,
        popup_rows=(),
        time_start_bp=100,
        time_end_bp=200,
        time_mean_bp=150,
        temporal_semantics=temporal_semantics,
    )


def test_context_analysis_preserves_zero_cardinality() -> None:
    evidence = _context_point_evidence(_point(record_count=0, temporal_semantics=None))

    assert evidence.sample_count == 0


def test_explicitly_refused_chronology_cannot_enter_interval_analysis() -> None:
    refused = _point(
        record_count=1,
        temporal_semantics={
            "comparability_posture": "refused",
            "refusal_reason_code": "source_age_system_not_comparable",
            "time_start_bp": 100,
            "time_end_bp": 200,
            "time_mean_bp": 150,
        },
    )
    legacy = _point(record_count=1, temporal_semantics=None)

    assert not _context_point_has_numeric_interval(refused)
    assert not _context_point_has_numeric_interval(legacy)


def test_site_span_and_occurrence_support_have_separate_denominators() -> None:
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 100,
        "time_end_bp": 200,
        "time_mean_bp": 150,
        "precision_posture": "site_sequence_interval",
    }
    site = _point(record_count=1, temporal_semantics=semantics)
    occurrence = _point(
        record_count=1,
        temporal_semantics={**semantics, "precision_posture": "sample_interval"},
    )
    mismatched = replace(site, time_start_bp=101)
    refused = replace(
        site, temporal_semantics={**semantics, "refusal_reason_code": "refused"}
    )
    mean_only = replace(
        site,
        time_start_bp=None,
        time_end_bp=None,
        temporal_semantics={**semantics, "time_start_bp": None, "time_end_bp": None},
    )
    partial = replace(
        site,
        time_start_bp=None,
        temporal_semantics={**semantics, "time_start_bp": None},
    )
    negative = replace(
        site, time_start_bp=-1, temporal_semantics={**semantics, "time_start_bp": -1}
    )

    summary = _temporal_coverage_summary(
        (site, occurrence, mismatched, refused, mean_only, partial, negative)
    )

    assert summary["record_count"] == 7
    assert summary["site_span_record_count"] == 1
    assert summary["occurrence_support_record_count"] == 1
    assert summary["numeric_interval_record_count"] == 1
    assert not _context_point_has_numeric_interval(site)
    assert _context_point_has_numeric_interval(occurrence)

    rendered = _render_source_temporal_coverage(
        SimpleNamespace(
            methodology={"source_temporal_coverage": {"landclim_pollen": summary}}
        )
    )
    assert "1/7 declared site spans" in rendered
    assert "1/7 records with admitted occurrence support" in rendered
    assert "site spans do not establish occurrence" in rendered
    assert "counts may overlap" in rendered


def test_multiple_owned_occurrences_count_one_record_and_can_overlap_site_span() -> (
    None
):
    site_semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 100,
        "time_end_bp": 200,
        "time_mean_bp": 150,
        "precision_posture": "site_sequence_interval",
    }
    sample_semantics = {**site_semantics, "precision_posture": "sample_interval"}
    point = replace(
        _point(record_count=1, temporal_semantics=site_semantics),
        occurrence_supports=(
            ContextOccurrenceSupport("sample-a", 100, 200, sample_semantics),
            ContextOccurrenceSupport("sample-b", 100, 200, sample_semantics),
        ),
    )

    summary = _temporal_coverage_summary((point,))

    assert summary["site_span_record_count"] == 1
    assert summary["occurrence_support_record_count"] == 1


def test_context_analysis_refuses_boolean_adna_cardinalities() -> None:
    assert (
        _extract_human_points(
            [SimpleNamespace(latitude=59, longitude=18, sample_count=True)]
        )
        == ()
    )
    with pytest.raises(ValueError, match="sample_count"):
        _extract_human_points(
            [replace(_locality("controlled", 59, 18), sample_count=True)]
        )
    with pytest.raises(ValueError, match="sample_count"):
        _extract_animal_points(
            [{"latitude": 59, "longitude": 18, "sample_count": True}]
        )
