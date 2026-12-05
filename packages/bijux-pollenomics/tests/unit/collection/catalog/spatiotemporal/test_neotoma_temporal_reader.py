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
