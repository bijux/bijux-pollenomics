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


def test_csv_and_map_publish_the_same_scenario_counts(tmp_path) -> None:
    import csv

    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.csv_exports import (
        write_lake_evidence_richness_band_csv,
        write_lake_evidence_richness_registry_csv,
        write_lake_evidence_richness_scenario_csv,
    )
    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.scenario_features import (
        _build_scenario_feature_collection,
        _map_scenarios,
    )
    from tests.unit.analysis.fieldwork.lake_fieldwork_preparation.support import _report

    report = _report()
    expected = scenario_metrics.scenario_metric_map(report)
    for name, writer in (
        ("band", write_lake_evidence_richness_band_csv),
        ("registry", write_lake_evidence_richness_registry_csv),
        ("scenario", write_lake_evidence_richness_scenario_csv),
    ):
        path = tmp_path / f"{name}.csv"
        writer(path, report)
        with path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert rows
        for row in rows:
            metrics = expected[row["lake_token"]]
            for key in (
                "scenario_count",
                "scenario_ranked_count",
                "scenario_top20_presence_count",
            ):
                assert int(row[key]) == metrics[key]
    scenario = _map_scenarios(report)[0]
    features = _build_scenario_feature_collection(report, scenario)["features"]
    for feature in features:
        properties = feature["properties"]
        candidate = next(
            item.candidate
            for item in scenario["rows"]
            if item.candidate.lake_label == properties["name"]
        )
        for key in (
            "scenario_count",
            "scenario_ranked_count",
            "scenario_top20_presence_count",
        ):
            assert properties[key] == expected[candidate.lake_token][key]


def test_radius_csv_and_overlay_preserve_distinct_pollen_units(tmp_path) -> None:
    import csv
    from dataclasses import replace

    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.candidate_features import (
        _candidate_popup_rows,
    )
    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.csv_exports import (
        write_lake_evidence_richness_band_csv,
        write_lake_evidence_richness_scenario_csv,
    )
    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.scenario_features import (
        _build_scenario_feature_collection,
        _map_scenarios,
    )
    from tests.unit.analysis.fieldwork.lake_fieldwork_preparation.support import _report

    report = _report()
    first = report.assessments[0]
    bands = tuple(
        replace(
            band,
            nearby_pollen_record_count=3,
            time_aware_pollen_record_count=2,
            time_aware_pollen_lake_count=1,
            human_overlap_pollen_record_count=2,
            human_overlap_pollen_lake_count=1,
        )
        for band in first.band_scores
    )
    first = replace(first, band_scores=bands)
    report = replace(report, assessments=(first, *report.assessments[1:]))
    for name, writer in (
        ("band", write_lake_evidence_richness_band_csv),
        ("scenario", write_lake_evidence_richness_scenario_csv),
    ):
        path = tmp_path / f"{name}.csv"
        writer(path, report)
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        row = next(
            item
            for item in rows
            if item["lake_token"] == first.candidate.lake_token
            and item.get("radius_km", item.get("band_radius_km")) == "20"
        )
        assert row["time_aware_pollen_record_count"] == "2"
        assert row["time_aware_pollen_lake_count"] == "1"
        assert row["human_overlap_pollen_record_count"] == "2"
        assert row["human_overlap_pollen_lake_count"] == "1"
        if name == "scenario":
            aggregate = next(
                item for item in rows if item["scenario_key"] == "aggregate"
            )
            assert aggregate["time_aware_pollen_record_count"] == ""

    popup = {row["label"]: row["value"] for row in _candidate_popup_rows(first)}
    assert popup["20 km pollen context records with numeric chronology"] == "2"
    assert popup["20 km pollen lake candidates with numeric chronology"] == "1"
    scenario = next(
        row for row in _map_scenarios(report) if row["key"] == "lake-evidence-20km"
    )
    features = _build_scenario_feature_collection(report, scenario)["features"]
    feature = next(
        item
        for item in features
        if item["properties"]["name"] == first.candidate.lake_label
    )
    rows = {row["label"]: row["value"] for row in feature["properties"]["popup_rows"]}
    assert rows["Dated pollen context records"] == "2"
    assert rows["Dated pollen lake candidates"] == "1"


def test_sparse_bands_preserve_requested_exports_without_a_shortlist(tmp_path) -> None:
    import csv
    from dataclasses import replace
    import json

    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.csv_exports import (
        write_lake_evidence_richness_band_csv,
        write_lake_evidence_richness_registry_csv,
        write_lake_evidence_richness_scenario_csv,
    )
    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.payloads import (
        write_lake_evidence_richness_geojson,
    )
    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.scenario_features import (
        _map_scenarios,
    )
    from tests.unit.analysis.fieldwork.lake_fieldwork_preparation.support import _report

    complete = _report()
    radii = (10, 30)
    report = replace(
        complete,
        radii_km=radii,
        assessments=tuple(
            replace(
                assessment,
                band_scores=tuple(
                    band for band in assessment.band_scores if band.radius_km in radii
                ),
            )
            for assessment in complete.assessments
        ),
    )

    geojson = tmp_path / "lakes.geojson"
    write_lake_evidence_richness_geojson(geojson, report)
    for feature in json.loads(geojson.read_text())["features"]:
        popup = feature["properties"]["popup_rows"]
        fixed_band = [row["value"] for row in popup if row["label"].startswith("20 km")]
        assert fixed_band == ["Unavailable for requested radii"] * 6
    assert "lake-evidence-fieldwork" not in {
        row["key"] for row in _map_scenarios(report)
    }

    for name, writer in (
        ("band", write_lake_evidence_richness_band_csv),
        ("registry", write_lake_evidence_richness_registry_csv),
        ("scenario", write_lake_evidence_richness_scenario_csv),
    ):
        path = tmp_path / f"{name}.csv"
        writer(path, report)
        with path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert rows
        assert {
            (row["scenario_count"], row["scenario_ranked_count"]) for row in rows
        } == {("4", "3")}
        if name == "band":
            assert {row["band_radius_km"] for row in rows} == {"10", "30"}
        if name == "scenario":
            assert {row["scenario_key"] for row in rows} == {
                "aggregate",
                "radius_10km",
                "radius_30km",
            }
