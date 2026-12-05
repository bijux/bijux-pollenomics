"""Keep public LandClim interval claims tied to normalized source evidence."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re


def _table_row(text: str, label: str) -> list[str]:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("|")
    ]
    matches = [row for row in rows if row[0] == label]
    assert len(matches) == 1, label
    return matches[0]


def test_landclim_reader_interval_counts_follow_normalized_evidence() -> None:
    root = Path(__file__).resolve().parents[7]
    data = root / "data/landclim"
    features = json.loads(
        (data / "normalized/nordic_pollen_site_sequences.geojson").read_bytes()
    )["features"]
    summary = json.loads((data / "normalized/landclim_summary.json").read_bytes())
    review = json.loads((data / "review/spatiotemporal_review.json").read_bytes())
    postures = Counter(
        feature["properties"]["temporal_semantics"]["comparability_posture"]
        for feature in features
    )
    reasons = Counter(
        (
            feature["properties"]["temporal_semantics"]["comparability_posture"],
            feature["properties"]["temporal_semantics"]["refusal_reason_code"],
        )
        for feature in features
    )
    numeric = sum(
        feature["properties"]["time_start_bp"] is not None
        and feature["properties"]["time_end_bp"] is not None
        for feature in features
    )
    without_numeric = len(features) - numeric
    assert numeric == summary["numeric_site_interval_count"]
    assert numeric == review["numeric_site_interval_count"]
    assert without_numeric == review["unresolved_site_interval_count"]
    assert without_numeric == postures["unresolved"] + postures["refused"]
    assert reasons[("unresolved", "")] == 54
    assert reasons[("refused", "negative_bp")] == 112
    assert reasons[("refused", "partial_interval")] == 10
    unresolved = [
        feature["properties"]
        for feature in features
        if feature["properties"]["temporal_semantics"]["comparability_posture"]
        == "unresolved"
    ]
    assert all(
        row["source_url"] == "https://doi.org/10.1594/PANGAEA.900966"
        and row["record_id"].startswith("900966:")
        for row in unresolved
    )
    marquer = next(row for row in review["rows"] if row["dataset_id"] == "900966")
    assert marquer["unresolved_site_interval_count"] == len(unresolved)
    assert marquer["numeric_site_interval_count"] == 0

    docs = root / "docs/public/pollenomics-data"
    for page, numeric_label, missing_label in (
        (
            "sources/landclim.md",
            "sequences with numeric BP intervals",
            "sequences without numeric BP intervals",
        ),
        (
            "publications/landclim-exports.md",
            "rows with supported numeric time bounds",
            "rows without numeric time bounds",
        ),
    ):
        text = (docs / page).read_text()
        assert _table_row(text, numeric_label)[1] == str(numeric)
        missing = _table_row(text, missing_label)
        assert missing[1] == str(without_numeric)
        assert re.search(
            rf"\b{postures['unresolved']} unresolved Marquer\b", missing[2]
        )
        assert re.search(
            rf"\b{reasons[('refused', 'negative_bp')]} negative-BP\b", missing[2]
        )
        assert re.search(
            rf"\b{reasons[('refused', 'partial_interval')]} partial\b", missing[2]
        )

    overview = _table_row((docs / "overview/index.md").read_text(), "LandClim")
    assert re.search(rf"\b{numeric} sequences\b[^|]*numeric BP bounds", overview[2])
    assert re.search(rf"\b{without_numeric} lack numeric bounds\b", overview[2])
    assert re.search(rf"\b{postures['unresolved']} unresolved\b", overview[2])
    assert re.search(rf"\b{postures['refused']} refused\b", overview[2])

    semantics = _table_row(
        (docs / "evidence/temporal-semantics.md").read_text(), "LandClim"
    )
    assert semantics[2] == str(numeric)
    assert re.search(rf"\b{without_numeric} lack numeric bounds\b", semantics[3])
    assert re.search(rf"\b{postures['unresolved']} unresolved Marquer\b", semantics[3])
    assert re.search(
        rf"\b{reasons[('refused', 'negative_bp')]} negative-BP\b", semantics[3]
    )
    assert re.search(
        rf"\b{reasons[('refused', 'partial_interval')]} partial\b", semantics[3]
    )
