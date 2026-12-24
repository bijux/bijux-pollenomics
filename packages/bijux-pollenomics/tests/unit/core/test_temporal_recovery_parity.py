"""Temporal source decisions survive construction, JSON recovery and reporting."""

import json
from typing import Any, cast

import pytest

from bijux_pollenomics.core.temporal_semantics import (
    build_temporal_semantics,
    normalize_temporal_semantics_payload,
    temporal_semantics_has_numeric_interval,
)
from bijux_pollenomics.reporting.context.time import (
    feature_has_time,
    feature_time_payload,
)
from bijux_pollenomics.reporting.map_document.temporal_admission import (
    feature_temporal_admission,
)


@pytest.mark.parametrize(
    ("start", "end", "mean", "reason"),
    [
        (5, 10, 100, ""),
        (5, 10, 5, ""),
        (5, 10, 10, ""),
        (0, 0, 0, ""),
        (5, 10, None, ""),
        (5, 10, 7, "source_refusal"),
        (10, 5, 7, "source_refusal"),
        (10, 5, 7, ""),
        (5, 10, 7.5, ""),
        (None, None, None, ""),
    ],
)
def test_construction_and_json_recovery_retain_the_same_temporal_decision(
    start: Any, end: Any, mean: Any, reason: str
) -> None:
    constructed = build_temporal_semantics(
        source_family="controlled",
        evidence_class="interval",
        precision_posture="source",
        comparability_posture="numeric_interval",
        time_start_bp=start,
        time_end_bp=end,
        time_mean_bp=mean,
        refusal_reason_code=reason,
        uncertainty_notes=("source_note",),
    ).as_dict()
    raw = {
        **constructed,
        "comparability_posture": "numeric_interval",
        "time_start_bp": start,
        "time_end_bp": end,
        "time_mean_bp": mean,
        "refusal_reason_code": reason,
        "uncertainty_notes": ["source_note"],
    }
    recovered = normalize_temporal_semantics_payload(json.loads(json.dumps(raw)))
    for field in (
        "comparability_posture",
        "refusal_reason_code",
        "time_start_bp",
        "time_end_bp",
        "time_mean_bp",
        "duration_years",
        "temporal_window_key",
        "uncertainty_notes",
    ):
        assert recovered[field] == constructed[field], field
    assert normalize_temporal_semantics_payload(recovered) == recovered
    assert temporal_semantics_has_numeric_interval(
        recovered
    ) == temporal_semantics_has_numeric_interval(constructed)


def test_valid_interval_filter_and_mean_consuming_report_discard_unsupported_mean() -> (
    None
):
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 5,
        "time_end_bp": 10,
        "time_mean_bp": 100,
    }
    assert temporal_semantics_has_numeric_interval(semantics)
    recovered = normalize_temporal_semantics_payload(semantics)
    assert recovered["time_mean_bp"] is None
    assert recovered["uncertainty_notes"] == ["mean_outside_interval"]
    report = feature_time_payload(
        {
            "time_start_bp": 5,
            "time_end_bp": 10,
            "time_mean_bp": 100,
            "temporal_semantics": semantics,
        }
    )
    assert report["time_mean_bp"] is None
    notes = cast(dict[str, object], report["temporal_semantics"])["uncertainty_notes"]
    assert "mean_outside_interval" in cast(list[str], notes)


def test_source_refusal_survives_unsupported_schema() -> None:
    recovered = normalize_temporal_semantics_payload(
        {
            "schema_version": "temporal-semantics.v9",
            "comparability_posture": "numeric_interval",
            "refusal_reason_code": "source_access_refused",
            "time_start_bp": 5,
            "time_end_bp": 10,
        }
    )
    assert recovered["refusal_reason_code"] == "source_access_refused"
    assert recovered["comparability_posture"] == "refused"
    assert "unsupported_temporal_semantics_schema" in cast(
        list[str], recovered["uncertainty_notes"]
    )
    assert normalize_temporal_semantics_payload(recovered) == recovered


def test_report_does_not_replace_a_previously_discarded_mean() -> None:
    recovered = normalize_temporal_semantics_payload(
        {
            "comparability_posture": "numeric_interval",
            "time_start_bp": 5,
            "time_end_bp": 10,
            "time_mean_bp": 100,
        }
    )
    report = feature_time_payload(
        {"time_start_bp": 5, "time_end_bp": 10, "temporal_semantics": recovered}
    )
    assert report["time_mean_bp"] is None
    semantics = cast(dict[str, object], report["temporal_semantics"])
    assert semantics["time_mean_bp"] is None
    assert "mean_outside_interval" in cast(list[str], semantics["uncertainty_notes"])


@pytest.mark.parametrize("outer_mean", [None, 5])
def test_report_preserves_declared_nested_mean(outer_mean: int | None) -> None:
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 5,
        "time_end_bp": 10,
        "time_mean_bp": 5,
    }
    properties = {
        "time_start_bp": 5,
        "time_end_bp": 10,
        "temporal_semantics": semantics,
    }
    if outer_mean is not None:
        properties["time_mean_bp"] = outer_mean
    report = feature_time_payload(properties)
    assert report["time_mean_bp"] == 5
    assert cast(dict[str, object], report["temporal_semantics"])["time_mean_bp"] == 5


def test_report_refuses_conflicting_nested_and_outer_means() -> None:
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 5,
        "time_end_bp": 10,
        "time_mean_bp": 5,
    }
    report = feature_time_payload(
        {
            "time_start_bp": 5,
            "time_end_bp": 10,
            "time_mean_bp": 6,
            "temporal_semantics": semantics,
        }
    )
    assert report["time_mean_bp"] is None
    recovered = cast(dict[str, object], report["temporal_semantics"])
    assert recovered["comparability_posture"] == "refused"
    assert recovered["refusal_reason_code"] == "conflicting_temporal_mean"


@pytest.mark.parametrize(
    ("start", "end", "reason"),
    [
        (-1, 10, "negative_bp"),
        (10, 5, "reversed_interval"),
        (None, 10, "partial_interval"),
    ],
)
def test_invalid_outer_bounds_cannot_repopulate_a_nested_mean(
    start: int | None, end: int, reason: str
) -> None:
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 5,
        "time_end_bp": 10,
        "time_mean_bp": 5,
    }
    report = feature_time_payload(
        {"time_start_bp": start, "time_end_bp": end, "temporal_semantics": semantics}
    )
    assert report["time_start_bp"] is None
    assert report["time_end_bp"] is None
    assert report["time_mean_bp"] is None
    assert report["time_year_bp"] is None
    nested = cast(dict[str, object], report["temporal_semantics"])
    assert nested["refusal_reason_code"] == reason
    assert nested["comparability_posture"] == "refused"


def test_nested_only_interval_is_not_promoted_to_an_outer_point() -> None:
    source = {
        "temporal_semantics": {
            "comparability_posture": "numeric_interval",
            "time_start_bp": 5,
            "time_end_bp": 10,
            "time_mean_bp": 5,
        }
    }
    assert feature_temporal_admission(source) == ("refused", None)
    report = feature_time_payload(source)
    assert report["time_mean_bp"] is None and report["time_year_bp"] is None
    semantics = cast(dict[str, object], report["temporal_semantics"])
    assert (
        semantics["time_start_bp"],
        semantics["time_end_bp"],
        semantics["time_mean_bp"],
    ) == (5, 10, 5)
    assert feature_temporal_admission(report) == ("refused", None)
    assert not feature_has_time(source)
