"""Separate signed source-order diagnostics from analytical age admission."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology.quality import (
    assess_neotoma_chronology_quality,
)
from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
)

from .quality_source import source


def _signed_claim(
    point: float, younger: float | None, older: float | None
) -> dict[str, object]:
    raw = {
        "agetype": "Calendar years BP",
        "age": point,
        "ageyounger": younger,
        "ageolder": older,
    }
    posture = age_temporal_posture(raw)
    return {
        "source_age_value": point,
        "source_age_younger": younger,
        "source_age_older": older,
        "source_payload": raw,
        "calibration_status": posture["calibration_status"],
        "comparability_status": posture["comparability_status"],
        "admission_reason": posture["reason_code"],
        "refusal_reason": posture["reason_code"],
        "younger_bp": posture["younger_bp"],
        "older_bp": posture["older_bp"],
    }


@pytest.mark.parametrize(
    "point,younger,older", [(-10.0, None, None), (5.0, -10.0, 10.0)]
)
def test_signed_native_point_is_descriptive_but_analytically_refused(
    point: float, younger: float | None, older: float | None
) -> None:
    data = source()
    data["age_claims"][0].update(_signed_claim(point, younger, older))
    original = deepcopy(data)
    result = assess_neotoma_chronology_quality(**data)
    assert data == original
    assert data["age_claims"][0]["comparability_status"] == "refused"
    assert data["age_claims"][0]["admission_reason"] == "negative_bp"
    assert result["claim_diagnostics"]["age:1"]["point_status"] == (
        "finite_signed_source_point_analytically_refused"
    )
    assert result["profiles"][0]["source_point_count"] == 3
    assert result["source_profile"]["eligibility_changed"] is False


@pytest.mark.parametrize(
    "point,younger,older,status",
    [
        (-1.0, -2.0, None, "source_point_partial_interval"),
        (-1.0, -2.0, -3.0, "source_point_reversed_interval"),
        (-1.0, -4.0, -2.0, "source_point_point_outside_interval"),
        (1.0, 0.0, 2.0, "source_negative_bp_reason_inconsistent"),
    ],
)
def test_refusal_marker_cannot_override_invalid_literal_support(
    point: float, younger: float | None, older: float | None, status: str
) -> None:
    data = source()
    data["age_claims"][0].update(
        source_age_value=point,
        source_age_younger=younger,
        source_age_older=older,
        comparability_status="refused",
        admission_reason="negative_bp",
        refusal_reason="negative_bp",
        calibration_status="not_applicable",
        younger_bp=None,
        older_bp=None,
        source_payload={
            "agetype": "Calendar years BP",
            "age": point,
            "ageyounger": younger,
            "ageolder": older,
        },
    )
    result = assess_neotoma_chronology_quality(**data)
    assert result["claim_diagnostics"]["age:1"]["point_status"] == status
    assert result["profiles"][0]["source_point_count"] == 2


def test_signed_projection_must_match_its_native_payload() -> None:
    data = source()
    data["age_claims"][0].update(_signed_claim(-10.0, None, None))
    data["age_claims"][0]["source_payload"]["age"] = -20.0
    result = assess_neotoma_chronology_quality(**data)
    assert result["claim_diagnostics"]["age:1"]["point_status"] == (
        "source_point_native_payload_mismatch"
    )
    assert result["profiles"][0]["source_point_count"] == 2


@pytest.mark.parametrize(
    "point,younger,older,native_field,native_value,status",
    [
        (1.0, -2.0, 2.0, "age", True, "source_point_invalid_point_age"),
        (-1.0, -2.0, 0.0, "ageolder", False, "source_point_invalid_interval_bound"),
    ],
)
def test_native_boolean_cannot_masquerade_as_numeric_projection(
    point: float,
    younger: float,
    older: float,
    native_field: str,
    native_value: bool,
    status: str,
) -> None:
    data = source()
    data["age_claims"][0].update(_signed_claim(point, younger, older))
    data["age_claims"][0]["source_payload"][native_field] = native_value
    result = assess_neotoma_chronology_quality(**data)
    assert result["claim_diagnostics"]["age:1"]["point_status"] == status
    assert result["profiles"][0]["source_point_count"] == 2


def test_equal_integer_and_float_native_ages_remain_supported() -> None:
    data = source()
    data["age_claims"][0].update(_signed_claim(-1.0, -2.0, 0.0))
    data["age_claims"][0]["source_payload"].update(age=-1, ageyounger=-2, ageolder=0)
    result = assess_neotoma_chronology_quality(**data)
    assert result["claim_diagnostics"]["age:1"]["point_status"] == (
        "finite_signed_source_point_analytically_refused"
    )


@pytest.mark.parametrize(
    "field,value", [("younger_bp", 0), ("older_bp", 0), ("refusal_reason", None)]
)
def test_refused_claim_must_not_carry_admitted_bounds_or_conflicting_reason(
    field: str, value: object
) -> None:
    data = source()
    data["age_claims"][0].update(_signed_claim(-1.0, None, None))
    data["age_claims"][0][field] = value
    result = assess_neotoma_chronology_quality(**data)
    assert result["claim_diagnostics"]["age:1"]["point_status"] == (
        "source_signed_refusal_posture_inconsistent"
    )
    assert result["profiles"][0]["source_point_count"] == 2


def test_signed_claim_cannot_change_the_native_calibration_status() -> None:
    data = source()
    data["age_claims"][0].update(_signed_claim(-1.0, None, None))
    data["age_claims"][0]["calibration_status"] = "calibrated"
    result = assess_neotoma_chronology_quality(**data)
    assert result["claim_diagnostics"]["age:1"]["point_status"] == (
        "source_negative_bp_reason_inconsistent"
    )


def test_missing_and_foreign_owner_never_become_signed_points() -> None:
    data = source()
    data["age_claims"][0].update(_signed_claim(-10.0, None, None))
    data["age_claims"][0]["collection_unit_id"] = "core:foreign"
    data["age_claims"][1]["source_age_value"] = None
    result = assess_neotoma_chronology_quality(**data)
    assert (
        "sample_age_ownership_mismatch" in result["claim_diagnostics"]["age:1"]["flags"]
    )
    assert (
        result["claim_diagnostics"]["age:2"]["point_status"]
        == "missing_source_point_age"
    )
    assert result["profiles"][0]["source_point_count"] == 1
