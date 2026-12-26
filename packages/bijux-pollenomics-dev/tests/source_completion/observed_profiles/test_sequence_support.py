"""Unknown source cells split recurrence and cannot establish continuous presence."""

from __future__ import annotations

import json

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.sequence_support import (
    sequence_support,
)

from .test_endpoints import frame


def test_unknown_middle_does_not_join_two_recorded_detections() -> None:
    raw = frame()
    raw["observations"][1]["historical_count"] = 2
    result = sequence_support(raw, raw["observations"], [])
    runs = [row for row in result["runs"] if row["dataset_id"] == "neotoma:dataset:1"]
    assert [row["run_status"] for row in runs] == [
        "isolated_reported_native_sample"
    ] * 2
    assert [row["positive_sample_ids"] for row in runs] == [
        ["neotoma:sample:1"],
        ["neotoma:sample:3"],
    ]
    profile = result["sample_profiles"][0]
    assert profile["sample_detection_fraction_lower"] == "2/3"
    assert profile["sample_detection_fraction_upper"] == "1"
    assert profile["duration_lower_bp"] is profile["duration_upper_bp"] is None
    assert "farming" not in profile["duration_status"]
    assert profile["farming_onset_status"] == "not_inferred_from_first_observed_grain"


def test_a_zero_for_one_present_channel_does_not_close_all_unreported_taxa() -> None:
    raw = frame()
    result = sequence_support(raw, raw["observations"], [])
    assert (
        result["sample_cells"][2]["historical_status"]
        == "reported_zero_in_present_channel"
    )
    assert result["sample_profiles"][0]["sample_detection_fraction_upper"] == "1"


def test_reversing_native_depth_order_refuses_sequence_claims() -> None:
    raw = frame()
    for sample in raw["samples"][:3]:
        fields = json.loads(sample["source_sample_support"])
        fields["source_sample_ordinal"] = 2 - fields["source_sample_ordinal"]
        sample["source_sample_support"] = json.dumps(fields)
    result = sequence_support(raw, raw["observations"], [])
    profile = result["sample_profiles"][0]
    assert (
        profile["source_order_status"] == "requires_source_depth_order_reconciliation"
    )
    assert result["runs"][0]["run_status"] == "unavailable_depth_order_reconciliation"


def test_window_and_sample_fractions_have_separate_declared_denominators() -> None:
    raw = frame()
    cells = [
        {
            "dataset_id": "neotoma:dataset:1",
            "chronology_id": "model",
            "window": i,
            "positive_sample_ids": ["sample"] if i == 0 else [],
            "observable_samples": 1 if i == 0 else 0,
            "sample_count": 1 if i == 0 else 0,
        }
        for i in range(25)
    ]
    result = sequence_support(raw, raw["observations"], cells)
    assert result["window_profiles"][0]["window_detection_fraction_lower"] == "1/25"
    assert result["window_profiles"][0]["window_detection_fraction_upper"] == "1"
    assert result["sample_profiles"][0]["sample_detection_fraction_lower"] == "1/3"
