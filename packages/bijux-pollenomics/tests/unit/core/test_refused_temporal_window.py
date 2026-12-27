"""Source refusals never become analytical time-window support."""

import json

import pytest

from bijux_pollenomics.core.temporal_semantics import (
    build_temporal_semantics,
    normalize_temporal_semantics_payload,
    temporal_semantics_has_numeric_interval,
)
from bijux_pollenomics.reporting.context.time import feature_time_payload


@pytest.mark.parametrize("reason", ["conflicting_temporal_bounds", ""])
def test_refused_builder_and_recovery_do_not_admit_source_bounds(reason: str) -> None:
    built = build_temporal_semantics(
        source_family="source",
        evidence_class="site",
        precision_posture="source",
        comparability_posture="refused",
        time_start_bp=1200,
        time_end_bp=2000,
        time_mean_bp=1600,
        refusal_reason_code=reason,
    ).as_dict()
    raw = {**built, "time_start_bp": 1200, "time_end_bp": 2000, "time_mean_bp": 1600}
    recovered = normalize_temporal_semantics_payload(raw)
    for value in (built, recovered):
        assert value["comparability_posture"] == "refused"
        assert value["temporal_window_key"] == "unresolved"
        assert all(
            value[key] is None
            for key in (
                "time_start_bp",
                "time_end_bp",
                "time_mean_bp",
                "duration_years",
            )
        )
        assert value["noncomparable_source_bounds"] == {
            "time_start_bp": 1200,
            "time_end_bp": 2000,
            "time_mean_bp": 1600,
        }
        assert not temporal_semantics_has_numeric_interval(value)
        assert (
            normalize_temporal_semantics_payload(json.loads(json.dumps(value))) == value
        )


@pytest.mark.parametrize("missing", [None, "", "   "])
def test_null_optional_text_does_not_create_a_refusal(missing: str | None) -> None:
    raw = {
        "source_family": None,
        "evidence_class": None,
        "precision_posture": None,
        "comparability_posture": "numeric_interval",
        "time_start_bp": 1200,
        "time_end_bp": 2000,
        "refusal_reason_code": missing,
        "original_labels": [None, "  source label  "],
    }
    value = normalize_temporal_semantics_payload(raw)
    assert (
        value["source_family"]
        == value["evidence_class"]
        == value["precision_posture"]
        == ""
    )
    assert value["refusal_reason_code"] == ""
    assert value["comparability_posture"] == "numeric_interval"
    assert value["temporal_window_key"] == "late_holocene"
    assert value["original_labels"] == ["source label"]
    report = feature_time_payload(
        {"time_start_bp": 1200, "time_end_bp": 2000, "temporal_semantics": raw}
    )
    assert report["temporal_window_key"] == "late_holocene"


def test_inferred_refusal_preserves_noncomparable_bounds() -> None:
    value = normalize_temporal_semantics_payload(
        {
            "comparability_posture": "numeric_interval",
            "time_start_bp": -5,
            "time_end_bp": 10,
        }
    )
    assert value["comparability_posture"] == "refused"
    assert value["temporal_window_key"] == "unresolved"
    assert value["noncomparable_source_bounds"] == {
        "time_start_bp": -5,
        "time_end_bp": 10,
    }


@pytest.mark.parametrize("field", ["comparability_posture", "refusal_reason_code"])
@pytest.mark.parametrize("invalid", [False, 42, ["refused"]])
def test_malformed_nonnull_decision_text_is_refused(
    field: str, invalid: object
) -> None:
    raw = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 1200,
        "time_end_bp": 2000,
        field: invalid,
    }
    value = normalize_temporal_semantics_payload(raw)
    assert value["comparability_posture"] == "refused"
    assert value["refusal_reason_code"] == "malformed_temporal_semantics"
    assert value["temporal_window_key"] == "unresolved"


def test_report_keeps_explicit_refusal_out_of_analytical_window() -> None:
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 1200,
        "time_end_bp": 2000,
        "time_mean_bp": 1600,
        "refusal_reason_code": "conflicting_temporal_bounds",
    }
    report = feature_time_payload(
        {
            "time_start_bp": 1200,
            "time_end_bp": 2000,
            "time_mean_bp": 1600,
            "time_label": "source display",
            "temporal_semantics": semantics,
        }
    )
    assert report["temporal_window_key"] == "unresolved"
    assert report["time_start_bp"] is None and report["time_end_bp"] is None
    assert report["time_label"] == "source display"
    nested = report["temporal_semantics"]
    assert isinstance(nested, dict)
    assert nested["noncomparable_source_bounds"]["time_start_bp"] == 1200


def test_genuine_text_is_not_treated_as_null() -> None:
    raw = {
        "source_family": "None",
        "evidence_class": "source",
        "comparability_posture": "numeric_interval",
        "time_start_bp": 1200,
        "time_end_bp": 2000,
        "refusal_reason_code": "None",
    }
    value = normalize_temporal_semantics_payload(raw)
    assert value["source_family"] == "None"
    assert value["refusal_reason_code"] == "None"
    assert value["comparability_posture"] == "refused"
    assert value["temporal_window_key"] == "unresolved"


def test_unsupported_schema_preserves_only_noncomparable_source_bounds() -> None:
    value = normalize_temporal_semantics_payload(
        {
            "schema_version": "temporal-semantics.v9",
            "comparability_posture": "numeric_interval",
            "time_start_bp": 1200,
            "time_end_bp": 2000,
        }
    )
    assert value["refusal_reason_code"] == "unsupported_temporal_semantics_schema"
    assert value["temporal_window_key"] == "unresolved"
    assert value["time_start_bp"] is None
    assert value["noncomparable_source_bounds"] == {
        "time_start_bp": 1200,
        "time_end_bp": 2000,
    }
    assert normalize_temporal_semantics_payload(json.loads(json.dumps(value))) == value
