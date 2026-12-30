"""Governed age-system policy for SEAD chronology records."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation

from ......core.bp_time import normalize_bp_interval
from ......core.text import clean_optional_text
from ...acquisition.fetch import parse_optional_int
from ...catalog.site_inventory.dating_parents import dating_parent_interval_refusal
from ...catalog.site_inventory.temporal import (
    require_source_limit_epoch,
    sead_dating_has_qualified_single_bound,
    sead_dating_interval,
    sead_dating_uncertainty_reason,
    sead_dendro_is_open_ended,
    sead_dendro_uncertainty_reference_reason,
    sead_dendro_unknown_single_bound,
    sead_invalid_historical_year,
    sead_rounding_hides_negative_bp,
)
from .models import SeadAgePolicy

CALIBRATED_BP_AGE_TYPES = frozenset(
    {
        "cal bp",
        "calibrated years bp",
        "calendar years before present",
    }
)
CALENDAR_CE_AGE_TYPES = frozenset({"ad", "ce", "anno domini", "common era"})
CALENDAR_BCE_AGE_TYPES = frozenset({"bc", "bce", "before christ", "before common era"})


def sead_claim_age_policy(
    kind: str,
    source_row: Mapping[str, object],
    *,
    bounded: bool = False,
    source_limits: bool = False,
    legacy_dendro_qualifiers: bool = False,
    legacy_historical_years: bool = False,
) -> SeadAgePolicy:
    """Classify a source chronology without silently combining age systems."""
    require_source_limit_epoch(bounded=bounded, source_limits=source_limits)
    if (
        type(legacy_dendro_qualifiers) is not bool
        or type(legacy_historical_years) is not bool
    ):
        raise ValueError("SEAD historical chronology policies must be boolean")
    source_age_type = clean_optional_text(source_row.get("age_type"))
    normalized_age_type = " ".join(source_age_type.casefold().split())
    interval = normalize_bp_interval(
        parse_optional_int(source_row.get("time_start_bp")),
        parse_optional_int(source_row.get("time_end_bp")),
    )
    if kind == "relative_period":
        return non_comparable_age_policy(
            source_age_type="relative_period",
            source_age_unit="source_relative_period",
            calibration_status="not_calibrated",
            comparability_status="context_only",
            reason_code="relative_period_requires_governed_mapping",
        )
    if kind == "geochronology":
        return non_comparable_age_policy(
            source_age_type="radiometric_age_unspecified",
            source_age_unit="source_years",
            calibration_status="unknown",
            comparability_status="context_only",
            reason_code="geochronology_calibration_posture_unknown",
        )
    if kind == "analysis_entity_age":
        return non_comparable_age_policy(
            source_age_type="analysis_entity_age_unspecified",
            source_age_unit="source_years",
            calibration_status="unknown",
            comparability_status="unresolved",
            reason_code="analysis_entity_age_basis_unspecified",
        )

    if normalized_age_type in CALIBRATED_BP_AGE_TYPES:
        transformation_id = "sead-cal-bp-canonical-interval-v1"
        source_age_unit = "years_bp"
        calibration_status = "calibrated"
    elif normalized_age_type in CALENDAR_CE_AGE_TYPES | CALENDAR_BCE_AGE_TYPES:
        transformation_id = "sead-calendar-year-to-cal-bp-1950-v1"
        source_age_unit = "calendar_year"
        calibration_status = "not_applicable"
    else:
        return non_comparable_age_policy(
            source_age_type=source_age_type or "unknown",
            source_age_unit="unknown",
            calibration_status="unknown",
            comparability_status="unresolved",
            reason_code="age_type_not_governed",
        )

    source_uncertainty_reason = (
        dating_parent_interval_refusal(source_row) if kind == "dating_range" else None
    )
    if source_uncertainty_reason is None and source_limits and kind == "dating_range":
        source_uncertainty_reason = sead_dating_uncertainty_reason(source_row)
    if source_uncertainty_reason is not None:
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="context_only",
            reason_code=source_uncertainty_reason,
            transformation_id=transformation_id,
        )

    if (
        bounded
        and kind == "dating_range"
        and sead_dating_has_qualified_single_bound(source_row)
    ):
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="context_only",
            reason_code="qualified_one_sided_interval",
            transformation_id=transformation_id,
        )

    uncertainty_reason = (
        sead_dendro_uncertainty_reference_reason(source_row)
        if kind == "dendrochronology"
        else None
    )
    if uncertainty_reason is not None:
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="unresolved",
            reason_code=uncertainty_reason,
            transformation_id=transformation_id,
        )

    if (
        kind == "dendrochronology"
        and not legacy_dendro_qualifiers
        and sead_dendro_unknown_single_bound(source_row)
    ):
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="unresolved",
            reason_code="unrecognized_dendro_single_bound_qualifier",
            transformation_id=transformation_id,
        )

    dendro_open = (
        clean_optional_text(source_row.get("uncertainty_label")).casefold() == "from"
        if legacy_dendro_qualifiers
        else sead_dendro_is_open_ended(source_row.get("uncertainty_label"))
    )
    if kind == "dendrochronology" and dendro_open:
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="context_only",
            reason_code=(
                "open_ended_dendro_to_uncertainty"
                if clean_optional_text(source_row.get("uncertainty_label")).casefold()
                == "to"
                else "open_ended_dendro_greater_than_uncertainty"
                if clean_optional_text(source_row.get("uncertainty_label")).casefold()
                == ">"
                else "open_ended_dendro_from_uncertainty"
            ),
            transformation_id=transformation_id,
        )

    source_fields = (
        ("low_value", "high_value")
        if kind == "dating_range"
        else ("age_younger", "age_older")
        if kind == "dendrochronology"
        else ()
    )
    if any(
        sead_rounding_hides_negative_bp(source_row.get(field), age_type="cal bp")
        for field in ("time_start_bp", "time_end_bp")
    ) or any(
        sead_rounding_hides_negative_bp(source_row.get(field), age_type=source_age_type)
        for field in source_fields
    ):
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="refused",
            reason_code="negative_bp",
            transformation_id=transformation_id,
        )

    if interval is not None and interval[0] < 0:
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="refused",
            reason_code="negative_bp",
            transformation_id=transformation_id,
        )
    if bounded and any(
        source_row.get(field) is not None
        and parse_optional_int(source_row.get(field)) is None
        for field in source_fields
    ):
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="refused",
            reason_code="invalid_native_interval",
            transformation_id=transformation_id,
        )
    if not legacy_historical_years and any(
        sead_invalid_historical_year(source_row.get(field), age_type=source_age_type)
        for field in source_fields
    ):
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="refused",
            reason_code="invalid_historical_year",
            transformation_id=transformation_id,
        )
    if interval is None:
        return non_comparable_age_policy(
            source_age_type=source_age_type,
            source_age_unit=source_age_unit,
            calibration_status=calibration_status,
            comparability_status="refused",
            reason_code="missing_or_invalid_canonical_interval",
            transformation_id=transformation_id,
        )
    # Check correspondence where native bounds are supplied; provenance custody
    # remains the responsibility of the source acquisition boundary.
    if (
        bounded
        and source_fields
        and any(field in source_row for field in source_fields)
    ):
        native_bounds = {
            "low_value": source_row.get(source_fields[0]),
            "high_value": source_row.get(source_fields[1]),
        }
        native_interval = sead_dating_interval(
            native_bounds,
            age_type=source_age_type,
            bounded=True,
            legacy_historical_years=legacy_historical_years,
        )
        if native_interval != interval:
            return non_comparable_age_policy(
                source_age_type=source_age_type,
                source_age_unit=source_age_unit,
                calibration_status=calibration_status,
                comparability_status="refused",
                reason_code="canonical_interval_mismatch",
                transformation_id=transformation_id,
            )
    return {
        "source_age_type": source_age_type,
        "source_age_unit": source_age_unit,
        "calibration_status": calibration_status,
        "comparability_status": "comparable",
        "younger_bp": interval[0],
        "older_bp": interval[1],
        "reason_codes": (),
        "transformation_id": transformation_id,
    }


def non_comparable_age_policy(
    *,
    source_age_type: str,
    source_age_unit: str,
    calibration_status: str,
    comparability_status: str,
    reason_code: str,
    transformation_id: str | None = None,
) -> SeadAgePolicy:
    """Return a policy result that carries no canonical numeric interval."""
    return {
        "source_age_type": source_age_type,
        "source_age_unit": source_age_unit,
        "calibration_status": calibration_status,
        "comparability_status": comparability_status,
        "younger_bp": None,
        "older_bp": None,
        "reason_codes": (reason_code,),
        "transformation_id": transformation_id,
    }


def source_interval_orientation(source_row: Mapping[str, object]) -> str:
    """Describe the source interval's original endpoint ordering."""
    start = parse_optional_int(source_row.get("time_start_bp"))
    end = parse_optional_int(source_row.get("time_end_bp"))
    if start is None or end is None:
        return "unavailable"
    if start < end:
        return "younger_to_older"
    if start > end:
        return "older_to_younger"
    return "point"


def native_interval_orientation(kind: str, source_row: Mapping[str, object]) -> str:
    """Describe the native endpoint pair before conversion or BP sorting.

    A missing endpoint, ungoverned age system or invalid calendar year has no
    admitted native direction. This is source metadata, not date validation.
    """
    fields = (
        ("low_value", "high_value")
        if kind == "dating_range"
        else ("age_younger", "age_older")
        if kind == "dendrochronology"
        else None
    )
    if fields is None:
        return "unavailable"
    values = [source_row.get(field) for field in fields]
    if any(isinstance(value, bool) for value in values):
        return "unavailable"
    if all(value is None for value in values):
        return "unavailable"
    if any(value is None for value in values):
        label = clean_optional_text(source_row.get("uncertainty_label")).casefold()
        if label in {"from", "from ca.", "to", ">"} or any(
            clean_optional_text(source_row.get(field))
            for field in ("low_qualifier", "high_qualifier")
        ):
            return "unavailable"
        point = next(value for value in values if value is not None)
        values = [point, point]
    try:
        start, end = (Decimal(str(value).strip()) for value in values)
    except (InvalidOperation, ValueError):
        return "unavailable"
    if not start.is_finite() or not end.is_finite():
        return "unavailable"
    age_type = " ".join(
        clean_optional_text(source_row.get("age_type")).casefold().split()
    )
    if age_type in CALENDAR_CE_AGE_TYPES | CALENDAR_BCE_AGE_TYPES:
        if start <= 0 or end <= 0:
            return "unavailable"
    elif age_type in CALIBRATED_BP_AGE_TYPES:
        if start < 0 or end < 0:
            return "unavailable"
    else:
        return "unavailable"
    if start == end:
        return "point"
    increasing_means_older = (
        age_type in CALENDAR_BCE_AGE_TYPES | CALIBRATED_BP_AGE_TYPES
    )
    older_first = (start > end) if increasing_means_older else (start < end)
    return "older_to_younger" if older_first else "younger_to_older"
