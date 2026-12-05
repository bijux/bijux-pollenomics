"""Compact site counts describe native ID/name combinations, not taxonomy."""

from pathlib import Path
from typing import Any, cast

from bijux_pollenomics.collection.sources.neotoma.site_inventory import (
    build_neotoma_site_rows_from_downloads,
    build_neotoma_site_snapshot_rows,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import nested, rows
from tests.unit.collection.sources.neotoma.relational.test_parent_refusals import (
    snapshot,
)


def test_site_and_dataset_count_source_id_name_pairs_without_resolving_taxonomy() -> (
    None
):
    source = download_row()
    sample = rows(nested(source, "site", "collectionunit", "dataset")["samples"])[0]
    sample["datum"] = [
        {"taxonid": 31, "variablename": "Betula", "value": 1},
        {"taxonid": 31, "variablename": "Betula", "value": 2},
        {"taxonid": 31, "variablename": "Quercus", "value": 3},
        {"taxonid": 31, "variablename": None, "value": 4},
        {"taxonid": None, "variablename": "Betula", "value": 5},
    ]
    sites = build_neotoma_site_rows_from_downloads([source])
    compact = build_neotoma_site_snapshot_rows(sites)
    dataset = cast(Any, compact[0]["collectionunits"])[0]["datasets"][0]
    assert sites[0]["taxon_count"] == dataset["taxon_count"] == 4
    relational = snapshot([source])
    assert len(relational["variables"]) == 2
    assert any(
        item["conflict_kind"] == "variable_identity_conflict"
        for item in relational["conflicts"]
    )


def test_public_reader_explains_recorded_count_without_reconstruction_claim() -> None:
    repository = Path(__file__).resolve().parents[8]
    page = (
        repository / "docs/public/pollenomics-data/publications/neotoma-exports.md"
    ).read_text(encoding="utf-8")
    assert "recorded compact `taxon_count` of 94" in page
    assert "distinct source taxon ID and reported-name combinations" in page
    assert "not a count of unique biological taxa" in page
    assert "cannot be reconstructed from the compact snapshot alone" in page
    assert "94 taxa" not in page


def test_missing_id_and_name_leave_site_and_dataset_counts_unavailable() -> None:
    source = download_row()
    sample = rows(nested(source, "site", "collectionunit", "dataset")["samples"])[0]
    sample["datum"] = [{"taxonid": None, "variablename": None, "value": 1}]
    sites = build_neotoma_site_rows_from_downloads([source])
    compact = build_neotoma_site_snapshot_rows(sites)
    dataset = cast(Any, compact[0]["collectionunits"])[0]["datasets"][0]
    assert sites[0]["taxon_count"] is None
    assert dataset["taxon_count"] is None
    assert sites[0]["count_availability_schema"] == "neotoma-site-count-availability.v1"


def test_readers_match_retained_temporal_review_and_worked_site() -> None:
    from collections import Counter
    import json

    repository = Path(__file__).resolve().parents[8]
    review = json.loads(
        (repository / "data/neotoma/review/temporal_review.json").read_text()
    )
    assert (
        review["source_site_denominator"],
        review["governed_country_projected_site_count"],
        review["excluded_site_count"],
    ) == (200, 193, 7)
    assert review["comparability_posture_counts"] == {
        "contextual_label_only": 169,
        "unresolved": 24,
    }
    assert review["coverage_summary"]["compact_numeric_site_interval_count"] == 0
    for path in (
        "data/neotoma/normalized/nordic_pollen_sites.geojson",
        "docs/report/regions/nordic/nordic_pollen_sites.geojson",
    ):
        features = json.loads((repository / path).read_text())["features"]
        assert Counter(
            f["properties"]["temporal_semantics"]["comparability_posture"]
            for f in features
        ) == {"contextual_label_only": 169, "unresolved": 24}
        assert all(
            feature["properties"][key] is None
            for feature in features
            for key in ("time_start_bp", "time_end_bp", "time_mean_bp")
        )
        site = next(
            f["properties"] for f in features if f["properties"]["record_id"] == "13338"
        )
        assert all(
            site[key] is None
            for key in ("time_start_bp", "time_end_bp", "time_mean_bp")
        )
        assert (
            site["temporal_semantics"]["comparability_posture"]
            == "contextual_label_only"
        )
        assert any(row["value"] == "-52 to 9815" for row in site["popup_rows"])
    raw = json.loads(
        (repository / "data/neotoma/raw/neotoma_pollen_sites.json").read_text()
    )
    site = next(row for row in raw["rows"] if str(row["siteid"]) == "13338")
    assert site["taxon_count"] == 94
    assert site["age_ranges"][0]["ageyoung"] == -52
    assert site["age_ranges"][0]["ageold"] == 9815
    for path in (
        "docs/public/pollenomics-data/publications/neotoma-exports.md",
        "docs/public/pollenomics-data/sources/neotoma.md",
    ):
        page = (repository / path).read_text()
        assert "-52 to 9815" in page
        assert "contextual_label_only" in page
        assert "170 admitted numeric" not in page
        assert "0–9815" not in page
