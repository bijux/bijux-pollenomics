"""Consensus statistics retain each eligible scenario's full rank."""

from types import SimpleNamespace

from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets import (
    scenario_metrics,
)


def test_demotion_beyond_display_cutoff_cannot_improve_rank_statistics(
    monkeypatch,
) -> None:
    rows = [
        SimpleNamespace(
            candidate=SimpleNamespace(lake_token=f"lake-{i}"),
            aggregate_rank=i,
            fieldwork_rank=i,
        )
        for i in range(1, 26)
    ]
    report = SimpleNamespace(assessments=rows, radii_km=(10, 20, 30, 40, 50))
    monkeypatch.setattr(
        scenario_metrics,
        "fieldwork_rows",
        lambda report, top_n: sorted(
            report.assessments, key=lambda row: row.fieldwork_rank
        )[:top_n],
    )
    monkeypatch.setattr(
        scenario_metrics,
        "band_score",
        lambda row, radius: SimpleNamespace(band_rank=row.aggregate_rank),
    )
    target = rows[9]
    target.fieldwork_rank, rows[19].fieldwork_rank = 20, 10
    before = scenario_metrics.scenario_metric_map(report)[target.candidate.lake_token]
    target.fieldwork_rank, rows[24].fieldwork_rank = 25, 20
    after = scenario_metrics.scenario_metric_map(report)[target.candidate.lake_token]
    assert before["scenario_count"] == after["scenario_count"] == 7
    assert before["scenario_ranked_count"] == after["scenario_ranked_count"] == 7
    assert before["scenario_worst_rank"] == 20 and after["scenario_worst_rank"] == 25
    assert after["scenario_mean_rank"] > before["scenario_mean_rank"]
    assert (
        after["scenario_top20_presence_count"]
        == before["scenario_top20_presence_count"] - 1
    )
