"""Keep public LandClim interval claims tied to normalized source evidence."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re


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

    for page in (
        "sources/landclim.md",
        "publications/landclim-exports.md",
        "overview/index.md",
        "evidence/temporal-semantics.md",
    ):
        text = (root / "docs/public/pollenomics-data" / page).read_text()
        assert str(numeric) in text
        assert str(without_numeric) in text
        assert re.search(r"\b368\b", text) is None
