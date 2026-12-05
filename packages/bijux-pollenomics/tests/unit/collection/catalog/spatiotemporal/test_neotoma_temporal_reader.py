"""Keep public Neotoma temporal claims tied to the retained point layers."""

from collections import Counter
import json
from pathlib import Path


def _row(text: str, label: str = "Neotoma") -> list[str]:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("|")
    ]
    matches = [row for row in rows if row[0] == label]
    assert len(matches) == 1
    return matches[0]


def test_neotoma_temporal_reader_follows_governed_point_evidence() -> None:
    root = Path(__file__).resolve().parents[7]
    review = json.loads(
        (root / "data/neotoma/review/temporal_review.json").read_bytes()
    )
    counts = review["comparability_posture_counts"]
    assert review["source_site_denominator"] == 200
    assert review["governed_country_projected_site_count"] == 193
    assert review["excluded_site_count"] == 7
    assert counts == {"contextual_label_only": 169, "unresolved": 24}
    numeric = review["coverage_summary"]["compact_numeric_site_interval_count"]
    assert numeric == 0
    for path in (
        "data/neotoma/normalized/nordic_pollen_sites.geojson",
        "docs/report/regions/nordic/nordic_pollen_sites.geojson",
    ):
        features = json.loads((root / path).read_bytes())["features"]
        assert len(features) == review["governed_country_projected_site_count"]
        assert (
            Counter(
                feature["properties"]["temporal_semantics"]["comparability_posture"]
                for feature in features
            )
            == counts
        )
        assert all(
            feature["properties"][field] is None
            for feature in features
            for field in ("time_start_bp", "time_end_bp", "time_mean_bp")
        )

    docs = root / "docs/public/pollenomics-data"
    temporal = (docs / "evidence/temporal-semantics.md").read_text()
    row = _row(temporal)
    assert row[1] == "200 source sites; 193 projected points"
    assert row[2] == str(numeric)
    assert "169 contextual-only" in row[3] and "24 unresolved" in row[3]
    assert "7 excluded" in row[3]
    assert "**Neotoma** site age extrema are contextual" in temporal
    assert "**Neotoma** includes many numeric site spans" not in temporal
    posture = _row((docs / "sources/spatiotemporal-posture.md").read_text())
    assert "no numeric site intervals" in posture[2]
    assert "context" in posture[3] and "intervals overlap" not in posture[3]
    normalization = _row((docs / "sources/shared-normalization.md").read_text())
    assert "source age extrema are contextual" in normalization[2]
    assert "no numeric site intervals" in normalization[2]
    linkage = _row(
        (docs / "overview/provenance-and-publication-linkage.md").read_text(),
        "Neotoma pollen site",
    )
    assert "source age extrema are contextual" in linkage[2]
    assert "do not establish continuous coverage" in linkage[2]
    assert "or a sample-event date" in linkage[2]


def test_site_context_and_publication_examples_preserve_point_posture() -> None:
    root = Path(__file__).resolve().parents[7]
    review = json.loads(
        (root / "data/neotoma/review/temporal_review.json").read_bytes()
    )
    source_site = next(row for row in review["rows"] if row["site_id"] == "13338")
    assert source_site["comparability_posture"] == "contextual_label_only"
    for path in (
        "data/neotoma/normalized/nordic_pollen_sites.geojson",
        "docs/report/regions/nordic/nordic_pollen_sites.geojson",
    ):
        features = json.loads((root / path).read_bytes())["features"]
        site = next(
            f["properties"] for f in features if f["properties"]["record_id"] == "13338"
        )
        assert all(
            site[field] is None
            for field in ("time_start_bp", "time_end_bp", "time_mean_bp")
        )
        assert (
            site["temporal_semantics"]["precision_posture"]
            == "site_extrema_without_continuity"
        )
        age_rows = [
            row
            for row in site["popup_rows"]
            if row["label"] == "Age coverage (Calibrated radiocarbon years BP)"
        ]
        assert len(age_rows) == 1
        assert age_rows[0]["value"] == "-52 to 9815"

    docs = root / "docs/public/pollenomics-data"
    publication = (
        (docs / "publications/publication-types.md")
        .read_text()
        .split("### Construct A Typed Publication Claim", 1)[1]
        .split("\n### ", 1)[0]
    )
    assert "0–9815 BP coverage span" not in publication
    assert "site coverage spans 0–9815 BP" not in publication
    assert "source age extrema" in publication and "continuous coverage" in publication
    units = age_rows[0]["label"].removeprefix("Age coverage (").removesuffix(")")
    stated_age = f"{age_rows[0]['value']} {units.lower()}"
    assert f"of {stated_age}." in publication.lower()
    assert _row(publication, "supported predicate")[1].lower() == (
        f"source age extrema are {stated_age}"
    )
    neotoma = (docs / "sources/neotoma.md").read_text()
    chronology = neotoma.split("## Chronology Boundaries", 1)[1].split("## ", 1)[0]
    assert "point-layer BP span" not in chronology
    assert (
        "source age extrema" in chronology.lower()
        and "continuous coverage" in chronology
    )
    overview = _row((docs / "overview/index.md").read_text())
    assert str(review["governed_country_projected_site_count"]) in overview[1]
    assert str(review["source_site_denominator"]) in overview[1]
    matrix = (
        (docs / "sources/source-family-matrix.md")
        .read_text()
        .split("### Checked-In Stage Metrics", 1)[1]
        .split("\n### ", 1)[0]
    )
    matrix_row = _row(matrix)
    assert "200 normalized points" not in matrix_row[-1]
    assert "200 source sites" in matrix_row[-1] and "193" in matrix_row[-1]
    handbook = (docs / "overview/data-architecture-handbook.md").read_text()
    assert "site-level temporal comparability" not in _row(handbook)[2]
    map_inputs = (docs / "publications/map-inputs.md").read_text()
    assert "200 source sites" in map_inputs and "193" in map_inputs
    assert "report site context under its temporal posture" in map_inputs
