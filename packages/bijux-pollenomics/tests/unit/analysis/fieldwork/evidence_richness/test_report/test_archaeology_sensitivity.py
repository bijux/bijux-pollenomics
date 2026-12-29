"""Check score-policy correspondence at the ordinary evidence report boundary."""

import csv
from dataclasses import replace
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis import (
    build_lake_archaeology_sensitivity_payload,
    build_sweden_lake_evidence_richness_report,
    render_lake_archaeology_sensitivity_markdown,
    write_lake_archaeology_sensitivity_csv,
    write_lake_archaeology_sensitivity_json,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness import (
    LakeEvidenceRichnessReport,
    LakeEvidenceSourceAnchor,
)
from bijux_pollenomics.core import build_temporal_semantics

from .support import _locality, _point_feature, _write_json


@pytest.fixture
def pollen_report(tmp_path: Path) -> LakeEvidenceRichnessReport:
    """Build a pollen-owned candidate without introducing a SVAR authority."""
    _write_json(
        tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson",
        {
            "type": "FeatureCollection",
            "features": [
                _point_feature(
                    source="Neotoma",
                    layer_key="neotoma-pollen",
                    layer_label="Neotoma pollen sites",
                    category="Pollen",
                    country="Sweden",
                    record_id="n1",
                    name="Lake Alpha",
                    latitude=57.0,
                    longitude=14.0,
                    description="Lake basin with deep sequence.",
                )
            ],
        },
    )
    return build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=(
            _locality("Alpha human cluster", 57.02, 14.02, sample_count=3),
        ),
        animal_localities=(),
        radii_km=(10,),
    )


@pytest.mark.parametrize(
    ("archaeology", "human", "direct", "total"),
    ((1.0, 0.0, 0.0, 0.25), (0.0, 1.0, 1.0, 0.40)),
)
def test_pollen_controls_replay_declared_band(
    pollen_report: LakeEvidenceRichnessReport,
    archaeology: float,
    human: float,
    direct: float,
    total: float,
) -> None:
    """Pure archaeology and combined human/direct cases preserve the pollen policy."""
    assessment = pollen_report.assessments[0]
    band = replace(
        assessment.band_scores[0],
        total_score=total,
        archaeology_signal=archaeology,
        human_signal=human,
        nearby_pollen_signal=0.0,
        animal_signal=0.0,
        diversity_signal=0.0,
    )
    controlled = replace(
        pollen_report,
        assessments=(
            replace(
                assessment,
                candidate=replace(assessment.candidate, direct_pollen_signal=direct),
                band_scores=(band,),
                aggregate_score=round(total * 0.30, 4),
            ),
        ),
    )
    true_baseline = build_lake_archaeology_sensitivity_payload(controlled)
    row = next(row for row in true_baseline["rows"] if row["profile_key"] == "baseline")
    assert row["band_scores"] == [{"radius_km": 10, "total_score": total}]
    assert row["aggregate_score"] == round(total * 0.30, 4)
    assert row["archaeology_signal_20km"] is None
    assert [profile["archaeology_weight"] for profile in true_baseline["profiles"]] == [
        0.21,
        0.25,
        0.33,
    ]


def test_pollen_nondefault_baseline_and_stale_inputs(
    pollen_report: LakeEvidenceRichnessReport,
    tmp_path: Path,
) -> None:
    """Keep valid 10 km output and reject inconsistent scores or declarations."""
    payload = build_lake_archaeology_sensitivity_payload(pollen_report)
    assessment = pollen_report.assessments[0]
    row = next(row for row in payload["rows"] if row["profile_key"] == "baseline")
    assert payload["radius_weights"] == {10: 0.30}
    assert row["aggregate_score"] == assessment.aggregate_score
    assert row["band_scores"][0]["total_score"] == assessment.band_scores[0].total_score
    assert row["archaeology_signal_20km"] is None
    assert "—" in render_lake_archaeology_sensitivity_markdown(payload)
    json_path = tmp_path / "sensitivity.json"
    csv_path = tmp_path / "sensitivity.csv"
    write_lake_archaeology_sensitivity_json(json_path, payload)
    write_lake_archaeology_sensitivity_csv(csv_path, payload)
    recorded = json.loads(json_path.read_bytes())
    assert (
        next(row for row in recorded["rows"] if row["profile_key"] == "baseline")[
            "band_scores"
        ]
        == row["band_scores"]
    )
    with csv_path.open(newline="", encoding="utf-8") as stream:
        csv_row = next(
            row for row in csv.DictReader(stream) if row["profile_key"] == "baseline"
        )

    assert csv_row["archaeology_signal_20km"] == ""
    assert float(csv_row["aggregate_score"]) == assessment.aggregate_score
    for broken, message in (
        (replace(assessment, aggregate_score=0.99), "producer aggregate"),
        (
            replace(
                assessment,
                band_scores=(replace(assessment.band_scores[0], total_score=0.99),),
            ),
            "producer bands",
        ),
    ):
        with pytest.raises(ValueError, match=message):
            build_lake_archaeology_sensitivity_payload(
                replace(pollen_report, assessments=(broken,))
            )
    with pytest.raises(ValueError, match="Unsupported lake candidate scoring policy"):
        build_lake_archaeology_sensitivity_payload(
            replace(
                pollen_report,
                methodology={
                    **pollen_report.methodology,
                    "candidate_source": "unknown",
                },
            )
        )
    with pytest.raises(ValueError, match="weights differ"):
        build_lake_archaeology_sensitivity_payload(
            replace(
                pollen_report,
                methodology={
                    **pollen_report.methodology,
                    "aggregate_radius_weights": {"10": 0.35},
                },
            )
        )


def test_archaeology_exports_separate_windows_layers_and_source_records(
    pollen_report: LakeEvidenceRichnessReport, tmp_path: Path
) -> None:
    assessment = pollen_report.assessments[0]
    semantics = build_temporal_semantics(
        source_family="controlled_sead",
        evidence_class="sead_dating_range",
        precision_posture="linked_record_interval",
        comparability_posture="numeric_interval",
        time_start_bp=1400,
        time_end_bp=1500,
    ).as_dict()
    first = LakeEvidenceSourceAnchor(
        source_record="owner-a",
        source_name="First layer",
        source_layer_key="sead-a",
        latitude=57,
        longitude=14,
        source_url="https://example.test/first",
        time_start_bp=1400,
        time_end_bp=1500,
        temporal_semantics=semantics,
        record_count=2,
    )
    second = replace(
        first, source_record="owner-b", source_layer_key="sead-b", record_count=4
    )
    controlled = replace(
        pollen_report,
        assessments=(
            replace(
                assessment,
                candidate=replace(
                    assessment.candidate, temporal_context_points=(first, second)
                ),
            ),
        ),
    )
    payload = build_lake_archaeology_sensitivity_payload(controlled)
    csv_path, json_path = tmp_path / "archaeology.csv", tmp_path / "archaeology.json"
    write_lake_archaeology_sensitivity_csv(csv_path, payload)
    write_lake_archaeology_sensitivity_json(json_path, payload)
    row = json.loads(json_path.read_bytes())["rows"][0]
    assert (
        row["temporal_context_window_count"]
        == row["sead_temporal_context_window_count"]
        == 1
    )
    assert (
        row["temporal_context_layer_window_count"]
        == row["sead_temporal_context_layer_window_count"]
        == 2
    )
    assert row["sead_temporal_context_record_count"] == 6
    with csv_path.open(encoding="utf-8", newline="") as stream:
        record = next(csv.DictReader(stream))
    assert (
        record["sead_temporal_context_windows"] == row["sead_temporal_context_windows"]
    )
    assert record["sead_temporal_context_layer_window_count"] == "2"
    markdown = render_lake_archaeology_sensitivity_markdown(payload)
    assert (
        "Distinct SEAD windows | SEAD layer–window observations | Numeric SEAD records"
        in markdown
    )
    assert "| 1 | 2 | 6 |" in markdown


def test_zero_weight_radius_cannot_produce_a_sensitivity_rank(
    pollen_report: LakeEvidenceRichnessReport, tmp_path: Path
) -> None:
    """Refuse zero-information aggregates while retaining mixed-radius baselines."""
    assert pollen_report.candidate_count > 0

    def report_for(radii: tuple[int, ...]) -> LakeEvidenceRichnessReport:
        return build_sweden_lake_evidence_richness_report(
            context_root=tmp_path,
            human_localities=(),
            animal_localities=(),
            radii_km=radii,
        )

    unweighted = report_for((15,))
    assert unweighted.candidate_count > 0
    assert unweighted.methodology["aggregate_radius_weights"] == {"15": 0.0}
    assert all(
        assessment.aggregate_score == 0.0 for assessment in unweighted.assessments
    )
    with pytest.raises(ValueError, match="positively weighted radius"):
        build_lake_archaeology_sensitivity_payload(unweighted)

    mixed = report_for((10, 15))
    baseline = build_lake_archaeology_sensitivity_payload(mixed)
    rows = {
        row["lake_token"]: row
        for row in baseline["rows"]
        if row["profile_key"] == "baseline"
    }
    assert baseline["radius_weights"] == {10: 0.30, 15: 0.0}
    for assessment in mixed.assessments:
        row = rows[assessment.candidate.lake_token]
        assert row["aggregate_score"] == assessment.aggregate_score
        assert row["band_scores"] == [
            {"radius_km": band.radius_km, "total_score": band.total_score}
            for band in assessment.band_scores
        ]


def test_svar_review_subset_remains_unavailable(tmp_path: Path) -> None:
    """The historical public source posture produces no comparative ranks."""
    _write_json(
        tmp_path / "svar/review/sweden_lake_candidate_registry.geojson",
        {"type": "FeatureCollection", "features": []},
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path, human_localities=(), animal_localities=()
    )
    result = build_lake_archaeology_sensitivity_payload(report)
    assert result["candidate_source"] == "svar_registry_authority_unavailable"
    assert result["refusal_reason"] == "governing_svar_registry_missing"
    assert result["evaluation_status"] == "not_evaluated_source_unavailable"
    assert result["profiles"] == [] and result["rows"] == []
    assert (
        "No archaeology profile or sensitivity rank was evaluated"
        in render_lake_archaeology_sensitivity_markdown(result)
    )
