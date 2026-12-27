"""Sample chronology claims and temporal admission posture."""

from __future__ import annotations

from collections.abc import Mapping
import copy
import math

from .....core.text import clean_optional_text
from .diagnostics import add_orphan
from .identifiers import digest, invalid_source_reference, optional_source_id


def build_age_claim(
    age: Mapping[str, object],
    *,
    occurrence: int,
    sample_id: str,
    dataset_id: str,
    collection_unit_id: str,
    site_id: str,
    country_code: str,
    default_source_id: str | None,
    chronology_ids_by_source: Mapping[str, str],
    source_snapshot_id: str,
    build_id: str,
    orphans: list[dict[str, object]],
) -> dict[str, object]:
    invalid_reference = isinstance(age.get("chronologyid"), bool) or (
        invalid_source_reference(age.get("chronologyid"))
    )
    chronology_source_id = (
        None if invalid_reference else optional_source_id(age.get("chronologyid"))
    )
    if invalid_reference:
        add_orphan(
            orphans,
            "age_claim",
            sample_id,
            "invalid_chronology_reference",
            source_value=age.get("chronologyid"),
        )
    chronology_id = (
        chronology_ids_by_source.get(chronology_source_id)
        if chronology_source_id is not None
        else None
    )
    if (
        chronology_source_id is not None
        and chronology_source_id not in chronology_ids_by_source
    ):
        add_orphan(
            orphans,
            "age_claim",
            sample_id,
            "chronology_not_found",
            source_value=age.get("chronologyid"),
        )
    temporal = age_temporal_posture(age)
    claim_digest = digest(
        {
            "sample_id": sample_id,
            "dataset_id": dataset_id,
            "source_payload": dict(age),
        }
    )
    result: dict[str, object] = {
        "chronology_claim_id": f"neotoma:age-claim:{claim_digest[:24]}:{occurrence}",
        "source_family": "neotoma",
        "source_record_id": sample_id,
        "subject_type": "sample",
        "subject_id": sample_id,
        "site_id": site_id,
        "collection_unit_id": collection_unit_id,
        "dataset_id": dataset_id,
        "country_code": country_code,
        "chronology_id": chronology_id,
        "chronology_name": copy.deepcopy(age.get("chronologyname")),
        "is_default_chronology": chronology_source_id == default_source_id
        if chronology_source_id is not None
        else False,
        "source_age_type": copy.deepcopy(age.get("agetype")),
        "source_age_value": copy.deepcopy(age.get("age")),
        "source_age_younger": copy.deepcopy(age.get("ageyounger")),
        "source_age_older": copy.deepcopy(age.get("ageolder")),
        "source_age_unit": "year"
        if "year" in clean_optional_text(age.get("agetype")).casefold()
        else None,
        "calibration_status": temporal["calibration_status"],
        "comparability_status": temporal["comparability_status"],
        "younger_bp": temporal["younger_bp"],
        "older_bp": temporal["older_bp"],
        "admission_reason": temporal["reason_code"],
        "refusal_reason": temporal["reason_code"]
        if temporal["comparability_status"] == "refused"
        else None,
        "source_payload": copy.deepcopy(dict(age)),
        "source_relation_path": (
            f"{dataset_id}/{sample_id}/ages/{claim_digest[:24]}:{occurrence}"
        ),
        "provenance_record_id": source_snapshot_id,
        "source_snapshot_id": source_snapshot_id,
        "build_id": build_id,
    }
    if invalid_reference:
        result["is_default_chronology"] = None
        result["chronology_reference_status"] = "invalid_source_reference"
    elif chronology_source_id is not None and chronology_id is None:
        result["chronology_reference_status"] = "source_chronology_not_found"
    return result


def age_temporal_posture(age: Mapping[str, object]) -> dict[str, object]:
    age_type = clean_optional_text(age.get("agetype"))
    if not age_type:
        return temporal_result(
            "unresolved", "unresolved", None, None, "missing_age_type"
        )
    if age_type == "Radiocarbon years BP":
        return temporal_result(
            "uncalibrated", "context_only", None, None, "uncalibrated_radiocarbon"
        )
    if age_type == "Varve years BP":
        return temporal_result(
            "not_calibrated", "context_only", None, None, "ungoverned_varve_basis"
        )
    if age_type not in {
        "Calibrated radiocarbon years BP",
        "Calendar years BP",
    }:
        return temporal_result(
            "unresolved", "unresolved", None, None, "unknown_age_type"
        )

    calibration_status = (
        "calibrated"
        if age_type == "Calibrated radiocarbon years BP"
        else "not_applicable"
    )
    # Missing/null bounds permit a reported point age. Malformed explicit
    # bounds must not be discarded to manufacture a comparable point interval.
    if any(
        age.get(field) is not None and finite_number(age.get(field)) is None
        for field in ("ageyounger", "ageolder")
    ):
        return temporal_result(
            calibration_status, "refused", None, None, "invalid_interval_bound"
        )
    younger = finite_number(age.get("ageyounger"))
    older = finite_number(age.get("ageolder"))
    if (younger is None) != (older is None):
        return temporal_result(
            calibration_status, "refused", None, None, "partial_interval"
        )
    if younger is None and older is None:
        point = finite_number(age.get("age"))
        if point is None:
            return temporal_result(
                calibration_status, "refused", None, None, "missing_numeric_age"
            )
        younger = older = point
    if younger is None or older is None:
        return temporal_result(
            calibration_status, "refused", None, None, "partial_interval"
        )
    if younger > older:
        return temporal_result(
            calibration_status, "refused", None, None, "reversed_interval"
        )
    if age.get("age") is not None:
        try:
            require_neotoma_point_age(
                age["age"],
                younger_bp=younger,
                older_bp=older,
                require_bounds=True,
                allow_negative_bp=True,
            )
        except ValueError as error:
            return temporal_result(
                calibration_status, "refused", None, None, str(error)
            )
    if younger < 0 or older < 0:
        return temporal_result(calibration_status, "refused", None, None, "negative_bp")
    return temporal_result(calibration_status, "comparable", younger, older, None)


def require_neotoma_point_age(
    value: object,
    *,
    younger_bp: object = None,
    older_bp: object = None,
    allow_negative_bp: bool = False,
    require_bounds: bool = False,
) -> int | float:
    """Require a finite point within its declared bounds before age-bin assignment.

    Signed native points require an explicit source profile. Comparable claims
    require their admitted interval; a bound-only claim supplies no point here.
    """
    point = finite_number(value)
    if point is None:
        raise ValueError("invalid_point_age")
    younger, older = finite_number(younger_bp), finite_number(older_bp)
    if (younger_bp is not None and younger is None) or (
        older_bp is not None and older is None
    ):
        raise ValueError("invalid_interval_bound")
    if (younger is None) != (older is None):
        raise ValueError("partial_interval")
    if require_bounds and younger is None:
        raise ValueError("missing_comparable_interval")
    if younger is not None and older is not None:
        if younger > older:
            raise ValueError("reversed_interval")
        if not younger <= point <= older:
            raise ValueError("point_outside_interval")
    if not allow_negative_bp and (
        point < 0
        or (younger is not None and younger < 0)
        or (older is not None and older < 0)
    ):
        raise ValueError("negative_bp")
    return point


def temporal_result(
    calibration_status: str,
    comparability_status: str,
    younger_bp: float | None,
    older_bp: float | None,
    reason_code: str | None,
) -> dict[str, object]:
    return {
        "calibration_status": calibration_status,
        "comparability_status": comparability_status,
        "younger_bp": younger_bp,
        "older_bp": older_bp,
        "reason_code": reason_code,
    }


def finite_number(value: object) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        finite = math.isfinite(value)
    except OverflowError:
        return None
    if not finite:
        return None
    return value
