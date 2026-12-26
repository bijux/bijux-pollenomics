from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.svar_population.replay import replay

REPOSITORY = Path(__file__).resolve().parents[5]


def test_historical_and_current_producers_compare_source_occurrences(
    tmp_path: Path,
) -> None:
    features = [
        {
            "type": "Feature",
            "properties": {"sjoid": "private-a", "name": "A"},
            "geometry": {"type": "Point", "coordinates": [14, 57]},
        },
        {
            "type": "Feature",
            "properties": {"sjoid": "private-b", "name": ""},
            "geometry": {"type": "Point", "coordinates": [15, 58]},
        },
        {
            "type": "Feature",
            "properties": {"sjoid": "private-a", "name": "A again"},
            "geometry": {"type": "Point", "coordinates": [14, 57]},
        },
        {
            "type": "Feature",
            "properties": {"name": "No identity"},
            "geometry": {"type": "Point", "coordinates": [14, 57]},
        },
        {"type": "Feature", "properties": None, "geometry": None},
        None,
    ]
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    report = replay(REPOSITORY, source, hashlib.sha256(source.read_bytes()).hexdigest())
    assert report["comparison"] == {
        "source_feature_count": 6,
        "screened_feature_count": 2,
        "excluded_feature_count": 4,
        "exclusion_reasons": {
            "identity_absent": 1,
            "feature_not_object": 1,
            "name_empty": 1,
            "properties_not_object": 1,
        },
        "selected_occurrences_match": True,
        "excluded_occurrences_match": True,
    }
    assert "private-a" not in str(report) and "private-b" not in str(report)
    assert report["historical_review_input_identified"] is False


def test_refuses_unpinned_source_before_historical_replay(tmp_path: Path) -> None:
    source = tmp_path / "source.json"
    source.write_text("{}")
    with pytest.raises(ValueError, match="declared identity"):
        replay(REPOSITORY, source, "0" * 64)


def test_refuses_changed_historical_and_current_null_name_decisions(
    tmp_path: Path,
) -> None:
    source = tmp_path / "null-name.json"
    feature = {
        "type": "Feature",
        "properties": {"sjoid": "x", "name": None},
        "geometry": {"type": "Point", "coordinates": [14, 57]},
    }
    source.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}))
    with pytest.raises(ValueError, match="screening occurrences differ"):
        replay(REPOSITORY, source, hashlib.sha256(source.read_bytes()).hexdigest())
