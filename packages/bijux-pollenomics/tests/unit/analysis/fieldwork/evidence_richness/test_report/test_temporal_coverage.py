from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.methodology import (
    _render_source_temporal_coverage,
)


@pytest.mark.parametrize(
    ("source", "extra", "note"),
    [
        (
            "neotoma_pollen",
            {
                "capture_posture": "calendar_comparable_system_context_without_compact_chronology",
                "distance_scoring_note": "Distance scoring remains unavailable",
            },
            "source BP-system context retained; compact numeric intervals withheld; distance scoring remains unavailable",
        ),
        (
            "sead_archaeology",
            {
                "capture_posture": "site_inventory_only",
                "distance_scoring_note": "Distance scoring remains unavailable",
            },
            "site inventory only in checked-in raw capture; distance scoring remains unavailable",
        ),
        (
            "landclim_pollen",
            {"temporal_support_note": "Sequence dates do not imply continuity"},
            "Sequence dates do not imply continuity",
        ),
    ],
)
def test_site_span_posture_retains_source_qualification(
    source: str, extra: dict[str, str], note: str
) -> None:
    item = {
        "record_count": 2,
        "numeric_interval_record_count": 0,
        "site_span_record_count": 1,
        "occurrence_support_record_count": 0,
        **extra,
    }
    report = SimpleNamespace(methodology={"source_temporal_coverage": {source: item}})
    rendered = _render_source_temporal_coverage(report)
    assert "1/2 declared site spans" in rendered
    assert "some records have declared site spans" in rendered
    assert "no records have admitted occurrence support" in rendered
    assert note in rendered


def test_legacy_summary_retains_numeric_interval_wording() -> None:
    report = SimpleNamespace(
        methodology={
            "source_temporal_coverage": {
                "neotoma_pollen": {
                    "record_count": 2,
                    "numeric_interval_record_count": 1,
                }
            }
        }
    )
    assert _render_source_temporal_coverage(report) == (
        "Neotoma 1/2 numeric-interval records (partial chronology coverage)"
    )


def test_empty_summary_does_not_claim_site_coverage() -> None:
    report = SimpleNamespace(
        methodology={
            "source_temporal_coverage": {
                "neotoma_pollen": {
                    "record_count": 0,
                    "numeric_interval_record_count": 0,
                    "site_span_record_count": 0,
                    "occurrence_support_record_count": 0,
                }
            }
        }
    )
    rendered = _render_source_temporal_coverage(report)
    assert "0/0 declared site spans" in rendered
    assert "no checked-in records" in rendered
    assert "some records have declared site spans" not in rendered
