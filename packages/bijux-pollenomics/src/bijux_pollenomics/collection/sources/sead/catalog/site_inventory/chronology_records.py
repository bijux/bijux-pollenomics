"""Build source-traceable SEAD chronology and bibliography records."""

from __future__ import annotations

from collections.abc import Mapping
import copy

from bijux_pollenomics.collection.sources.sead.acquisition.identifiers import (
    optional_sead_identifier,
    required_sead_identifier,
)
from bijux_pollenomics.core.bp_time import normalize_bp_interval
from bijux_pollenomics.core.text import clean_optional_text

from .temporal import (
    RELATIVE_AGE_BOUND_FIELDS,
    _normalized_period_label,
    _relative_interval_from_range,
    relative_age_bounds_status,
    relative_period_source_interval,
    sead_dating_interval,
    sead_invalid_historical_year,
    sead_rounding_hides_negative_bp,
    sead_year_loses_integer_precision,
)
from .values import parse_optional_int


def _source_year_value(
    value: object,
    *,
    age_type: str,
    bounded: bool = False,
    legacy_historical_years: bool = False,
) -> object:
    if (
        sead_rounding_hides_negative_bp(value, age_type=age_type)
        or (
            not legacy_historical_years
            and sead_invalid_historical_year(value, age_type=age_type)
        )
        or (bounded and sead_year_loses_integer_precision(value))
    ):
        return copy.deepcopy(value)
    parsed = parse_optional_int(value)
    return (
        copy.deepcopy(value)
        if bounded and value is not None and parsed is None
        else parsed
    )


def _build_relative_period_row(
    relative_date: dict[str, object],
    *,
    site_id: int,
    relative_age: Mapping[str, object],
    method: Mapping[str, object],
    uncertainty: Mapping[str, object],
    relation_identity: dict[str, int | None],
    bounded: bool = False,
    legacy_historical_years: bool = False,
) -> dict[str, object]:
    label = str(relative_age.get("label", "")).strip()
    description = str(relative_age.get("description", "")).strip()
    bounds = {
        name: copy.deepcopy(relative_age[name])
        for name in RELATIVE_AGE_BOUND_FIELDS
        if name in relative_age
    }
    bounds_status = relative_age_bounds_status(bounds)
    interval, interval_source = relative_period_source_interval(
        bounds,
        bounds_status,
        label,
        bounded=bounded,
        legacy_historical_years=legacy_historical_years,
    )
    return {
        **relation_identity,
        "site_id": site_id,
        "relative_date_id": required_sead_identifier(
            relative_date.get("relative_date_id")
        ),
        "relative_age_id": optional_sead_identifier(
            relative_date.get("relative_age_id")
        ),
        "dating_uncertainty_id": optional_sead_identifier(
            relative_date.get("dating_uncertainty_id")
        ),
        "method_id": optional_sead_identifier(relative_date.get("method_id")),
        "relative_age_label": label,
        "relative_age_description": description,
        "relative_age_abbreviation": str(relative_age.get("abbreviation", "")).strip(),
        "normalized_period_label": _normalized_period_label(label, description),
        "method_name": clean_optional_text(method.get("name"))
        or clean_optional_text(method.get("alternate_name")),
        "uncertainty_label": str(uncertainty.get("label", "")).strip(),
        "uncertainty_description": str(uncertainty.get("description", "")).strip(),
        "notes": clean_optional_text(relative_date.get("notes")),
        "interval_source": interval_source,
        "source_age_bounds": bounds,
        "source_age_bounds_status": bounds_status,
        "time_start_bp": interval[0] if interval is not None else None,
        "time_end_bp": interval[1] if interval is not None else None,
    }


def _build_dating_range_row(
    dating_range: dict[str, object],
    *,
    age_type: str,
    age_type_description: str,
    uncertainty: Mapping[str, object],
    relation_identity: dict[str, int | None],
    bounded: bool = False,
    legacy_historical_years: bool = False,
) -> dict[str, object]:
    interval = sead_dating_interval(
        dating_range,
        age_type=age_type,
        bounded=bounded,
        legacy_historical_years=legacy_historical_years,
    ) or (
        _relative_interval_from_range(dating_range, age_type=age_type, bounded=bounded)
    )
    return {
        **relation_identity,
        "analysis_dating_range_id": required_sead_identifier(
            dating_range.get("analysis_dating_range_id")
        ),
        "analysis_value_id": required_sead_identifier(
            dating_range.get("analysis_value_id")
        ),
        "age_type_id": optional_sead_identifier(dating_range.get("age_type_id")),
        "dating_uncertainty_id": optional_sead_identifier(
            dating_range.get("dating_uncertainty_id")
        ),
        "age_type": age_type,
        "age_type_description": age_type_description,
        "low_value": _source_year_value(
            dating_range.get("low_value"),
            age_type=age_type,
            bounded=bounded,
            legacy_historical_years=legacy_historical_years,
        ),
        "high_value": _source_year_value(
            dating_range.get("high_value"),
            age_type=age_type,
            bounded=bounded,
            legacy_historical_years=legacy_historical_years,
        ),
        "low_qualifier": clean_optional_text(dating_range.get("low_qualifier")),
        "high_qualifier": clean_optional_text(dating_range.get("high_qualifier")),
        "low_is_uncertain": bool(dating_range.get("low_is_uncertain")),
        "high_is_uncertain": bool(dating_range.get("high_is_uncertain")),
        "uncertainty_label": str(uncertainty.get("label", "")).strip(),
        "uncertainty_description": str(uncertainty.get("description", "")).strip(),
        "time_start_bp": interval[0] if interval is not None else None,
        "time_end_bp": interval[1] if interval is not None else None,
    }


def _build_analysis_entity_age_row(
    entity_age: dict[str, object],
    *,
    relation_identity: dict[str, int | None],
    bounded: bool = False,
) -> dict[str, object]:
    """Retain source age fields without assigning an unqualified BP basis."""
    return {
        **relation_identity,
        "analysis_entity_age_id": required_sead_identifier(
            entity_age.get("analysis_entity_age_id")
        ),
        "analysis_entity_id": required_sead_identifier(
            entity_age.get("analysis_entity_id")
        ),
        "chronology_id": optional_sead_identifier(entity_age.get("chronology_id")),
        "dating_specifier": clean_optional_text(entity_age.get("dating_specifier")),
        "age": _source_year_value(
            entity_age.get("age"), age_type="source", bounded=bounded
        ),
        "age_older": _source_year_value(
            entity_age.get("age_older"), age_type="source", bounded=bounded
        ),
        "age_younger": _source_year_value(
            entity_age.get("age_younger"), age_type="source", bounded=bounded
        ),
        "age_range": clean_optional_text(entity_age.get("age_range")),
        **(
            {
                "source_age_values": {
                    field: copy.deepcopy(entity_age[field])
                    for field in ("age", "age_younger", "age_older", "age_range")
                    if field in entity_age
                }
            }
            if bounded
            else {}
        ),
        "time_start_bp": None,
        "time_end_bp": None,
    }


def _geochronology_interval(
    geochronology_row: dict[str, object],
    *,
    uncertainty_label: object = None,
    bounded: bool = False,
) -> tuple[int, int] | None:
    if bounded and any(
        parse_optional_int(geochronology_row.get(field)) is None
        or sead_year_loses_integer_precision(geochronology_row.get(field))
        for field in ("age", "error_older", "error_younger")
    ):
        return None
    # A one-sided source limit cannot supply a closed BP interval.
    if (
        clean_optional_text(
            uncertainty_label or geochronology_row.get("uncertainty_label")
        )
        == ">"
    ):
        return None
    age = parse_optional_int(geochronology_row.get("age"))
    if age is None:
        return None
    error_older = parse_optional_int(geochronology_row.get("error_older")) or 0
    error_younger = parse_optional_int(geochronology_row.get("error_younger")) or 0
    if bounded and (error_older < 0 or error_younger < 0):
        # A signed error is not an established uncertainty magnitude. Retain
        # its source value without manufacturing a closed interval.
        return None
    return normalize_bp_interval(max(0, age - error_younger), age + error_older)


def _build_geochronology_row(
    geochronology_row: dict[str, object],
    *,
    interval: tuple[int, int] | None,
    uncertainty: Mapping[str, object],
    relation_identity: dict[str, int | None],
    bounded: bool = False,
) -> dict[str, object]:
    return {
        **relation_identity,
        "geochron_id": required_sead_identifier(geochronology_row.get("geochron_id")),
        "analysis_entity_id": required_sead_identifier(
            geochronology_row.get("analysis_entity_id")
        ),
        "dating_lab_id": optional_sead_identifier(
            geochronology_row.get("dating_lab_id")
        ),
        "lab_number": clean_optional_text(geochronology_row.get("lab_number")),
        "age": _source_year_value(
            geochronology_row.get("age"), age_type="source", bounded=bounded
        ),
        "error_older": _source_year_value(
            geochronology_row.get("error_older"), age_type="source", bounded=bounded
        ),
        "error_younger": _source_year_value(
            geochronology_row.get("error_younger"), age_type="source", bounded=bounded
        ),
        "notes": clean_optional_text(geochronology_row.get("notes")),
        "dating_uncertainty_id": optional_sead_identifier(
            geochronology_row.get("dating_uncertainty_id")
        ),
        "uncertainty_label": clean_optional_text(uncertainty.get("label")),
        "uncertainty_description": clean_optional_text(uncertainty.get("description")),
        "time_start_bp": interval[0] if interval is not None else None,
        "time_end_bp": interval[1] if interval is not None else None,
    }


def _dendro_date_interval(
    dendro_date: dict[str, object],
    *,
    age_type: str,
    bounded: bool = False,
    legacy_historical_years: bool = False,
) -> tuple[int, int] | None:
    return sead_dating_interval(
        {
            "low_value": dendro_date.get("age_younger"),
            "high_value": dendro_date.get("age_older"),
        },
        age_type=age_type,
        bounded=bounded,
        legacy_historical_years=legacy_historical_years,
    )


def _build_dendro_date_row(
    dendro_date: dict[str, object],
    *,
    age_type: str,
    interval: tuple[int, int] | None,
    uncertainty: Mapping[str, object],
    relation_identity: dict[str, int | None],
    bounded: bool = False,
    legacy_historical_years: bool = False,
) -> dict[str, object]:
    return {
        **relation_identity,
        "dendro_date_id": required_sead_identifier(dendro_date.get("dendro_date_id")),
        "analysis_entity_id": required_sead_identifier(
            dendro_date.get("analysis_entity_id")
        ),
        "age_type": age_type,
        "age_type_id": optional_sead_identifier(dendro_date.get("age_type_id")),
        "dating_uncertainty_id": optional_sead_identifier(
            dendro_date.get("dating_uncertainty_id")
        ),
        "age_older": _source_year_value(
            dendro_date.get("age_older"),
            age_type=age_type,
            bounded=bounded,
            legacy_historical_years=legacy_historical_years,
        ),
        "age_younger": _source_year_value(
            dendro_date.get("age_younger"),
            age_type=age_type,
            bounded=bounded,
            legacy_historical_years=legacy_historical_years,
        ),
        "age_range": clean_optional_text(dendro_date.get("age_range")),
        "dendro_lookup_id": optional_sead_identifier(
            dendro_date.get("dendro_lookup_id")
        ),
        "season_id": optional_sead_identifier(dendro_date.get("season_id")),
        "uncertainty_label": clean_optional_text(uncertainty.get("label")),
        "uncertainty_description": clean_optional_text(uncertainty.get("description")),
        "time_start_bp": interval[0] if interval is not None else None,
        "time_end_bp": interval[1] if interval is not None else None,
    }


def _analysis_entity_relation_identity(
    analysis_entity_id: int,
    *,
    physical_sample_id_by_analysis_entity_id: dict[int, int],
    sample_group_id_by_physical_sample_id: dict[int, int],
    dataset_id_by_analysis_entity_id: dict[int, int | None],
) -> dict[str, int | None]:
    """Preserve the source-key chain that owns an entity chronology claim."""
    physical_sample_id = physical_sample_id_by_analysis_entity_id.get(
        analysis_entity_id
    )
    sample_group_id = (
        sample_group_id_by_physical_sample_id.get(physical_sample_id)
        if physical_sample_id is not None
        else None
    )
    return {
        "analysis_entity_id": analysis_entity_id or None,
        "physical_sample_id": physical_sample_id,
        "sample_group_id": sample_group_id,
        "dataset_id": dataset_id_by_analysis_entity_id.get(analysis_entity_id),
    }


def _build_bibliography_row(
    *,
    biblio_id: int,
    source_kind: str,
    source_record_id: int,
    source_record_label: str,
    biblio: Mapping[str, object],
) -> dict[str, object]:
    return {
        "biblio_id": biblio_id,
        "source_kind": source_kind,
        "source_record_id": source_record_id,
        "source_record_label": source_record_label,
        "title": str(biblio.get("title", "")).strip(),
        "full_reference": str(biblio.get("full_reference", "")).strip(),
        "year": str(biblio.get("year", "")).strip(),
        "doi": str(biblio.get("doi", "")).strip(),
        "url": str(biblio.get("url", "")).strip(),
    }


def _deduplicate_bibliography_rows(
    rows: list[dict[str, object]],
) -> list[dict[str, object]]:
    unique_rows: dict[tuple[int, str, int], dict[str, object]] = {}
    for row in rows:
        key = (
            required_sead_identifier(row.get("biblio_id")),
            clean_optional_text(row.get("source_kind")),
            required_sead_identifier(row.get("source_record_id")),
        )
        unique_rows.setdefault(key, row)
    return list(unique_rows.values())
