"""Project SEAD chronology claims and intervals onto their owning sites."""

from __future__ import annotations

from dataclasses import dataclass, field

from bijux_pollenomics.collection.sources.sead.acquisition.identifiers import (
    optional_sead_identifier,
    required_sead_identifier,
)
from bijux_pollenomics.core.bp_time import normalize_bp_interval

from .chronology_records import (
    _analysis_entity_relation_identity,
    _build_analysis_entity_age_row,
    _build_dating_range_row,
    _build_dendro_date_row,
    _build_geochronology_row,
    _build_relative_period_row,
    _dendro_date_interval,
    _geochronology_interval,
)
from .dating_parents import (
    dating_endpoint_uncertainty,
    dating_parent_evidence,
    dating_parent_interval_refusal,
)
from .source_data.lookups import SeadLookupIndex, lookup_optional_reference
from .source_data.relations import SeadRelationIndex
from .source_data.source_tables import SeadInventorySourceRows
from .temporal import (
    _relative_interval_from_range,
    require_source_limit_epoch,
    sead_dating_interval,
    sead_dating_uncertainty_reason,
    sead_dendro_is_open_ended,
    sead_dendro_unknown_single_bound,
    sead_interval_is_canonical,
)
from .values import parse_optional_int

Row = dict[str, object]


@dataclass(frozen=True, slots=True)
class SeadChronologyProjection:
    """Retain site-owned chronology rows and separately derived intervals."""

    relative_date_ids_by_site: dict[int, set[int]]
    site_ids_by_relative_age_id: dict[int, set[int]]
    dating_range_counts_by_site: dict[int, int]
    numeric_dating_intervals_by_site: dict[int, list[tuple[int, int]]]
    contextual_period_intervals_by_site: dict[int, list[tuple[int, int]]]
    relative_period_rows_by_site: dict[int, list[Row]]
    dating_range_rows_by_site: dict[int, list[Row]]
    analysis_entity_age_rows_by_site: dict[int, list[Row]]
    geochronology_rows_by_site: dict[int, list[Row]]
    dendro_date_rows_by_site: dict[int, list[Row]]
    held_dating_parent_rows_by_site: dict[int, list[Row]] = field(default_factory=dict)


def project_site_chronology(
    source: SeadInventorySourceRows,
    relations: SeadRelationIndex,
    lookups: SeadLookupIndex,
    *,
    bounded: bool = False,
    source_limits: bool = False,
    legacy_historical_years: bool = False,
) -> SeadChronologyProjection:
    """Attach chronology records through exact native source relationships."""
    require_source_limit_epoch(bounded=bounded, source_limits=source_limits)
    relative_date_ids_by_site: dict[int, set[int]] = {}
    site_ids_by_relative_age_id: dict[int, set[int]] = {}
    dating_range_counts_by_site: dict[int, int] = {}
    numeric_dating_intervals_by_site: dict[int, list[tuple[int, int]]] = {}
    contextual_period_intervals_by_site: dict[int, list[tuple[int, int]]] = {}
    relative_period_rows_by_site: dict[int, list[Row]] = {}
    dating_range_rows_by_site: dict[int, list[Row]] = {}
    analysis_entity_age_rows_by_site: dict[int, list[Row]] = {}
    geochronology_rows_by_site: dict[int, list[Row]] = {}
    dendro_date_rows_by_site: dict[int, list[Row]] = {}
    for entity_age in source.analysis_entity_ages:
        analysis_entity_id = required_sead_identifier(
            entity_age.get("analysis_entity_id")
        )
        site_id = relations.site_by_analysis_entity.get(analysis_entity_id, 0)
        if not site_id:
            continue
        analysis_entity_age_rows_by_site.setdefault(site_id, []).append(
            _build_analysis_entity_age_row(
                entity_age,
                bounded=bounded,
                relation_identity=_analysis_entity_relation_identity(
                    analysis_entity_id,
                    physical_sample_id_by_analysis_entity_id=relations.physical_sample_by_analysis_entity,
                    sample_group_id_by_physical_sample_id=relations.sample_group_by_physical_sample,
                    dataset_id_by_analysis_entity_id=relations.dataset_by_analysis_entity,
                ),
            )
        )
    # Geochronology age calibration is unspecified; its source-unit
    # interval cannot establish a calendar-BP site envelope.
    for geochronology_row in source.geochronology_rows:
        analysis_entity_id = required_sead_identifier(
            geochronology_row.get("analysis_entity_id")
        )
        site_id = relations.site_by_analysis_entity.get(analysis_entity_id, 0)
        uncertainty = lookup_optional_reference(
            lookups.uncertainty_by_id,
            geochronology_row.get("dating_uncertainty_id"),
            {},
        )
        interval = _geochronology_interval(
            geochronology_row,
            uncertainty_label=uncertainty.get("label"),
            bounded=bounded,
        )
        if not site_id:
            continue
        geochronology_rows_by_site.setdefault(site_id, []).append(
            _build_geochronology_row(
                geochronology_row,
                interval=interval,
                uncertainty=uncertainty,
                bounded=bounded,
                relation_identity=_analysis_entity_relation_identity(
                    analysis_entity_id,
                    physical_sample_id_by_analysis_entity_id=relations.physical_sample_by_analysis_entity,
                    sample_group_id_by_physical_sample_id=relations.sample_group_by_physical_sample,
                    dataset_id_by_analysis_entity_id=relations.dataset_by_analysis_entity,
                ),
            )
        )
    for dendro_date in source.dendro_dates:
        analysis_entity_id = required_sead_identifier(
            dendro_date.get("analysis_entity_id")
        )
        site_id = relations.site_by_analysis_entity.get(analysis_entity_id, 0)
        age_type = lookup_optional_reference(
            lookups.age_type_by_id, dendro_date.get("age_type_id"), ""
        )
        uncertainty = lookup_optional_reference(
            lookups.uncertainty_by_id, dendro_date.get("dating_uncertainty_id"), {}
        )
        interval = _dendro_date_interval(
            dendro_date,
            age_type=age_type,
            bounded=bounded,
            legacy_historical_years=legacy_historical_years,
        )
        if not site_id:
            continue
        projected = _build_dendro_date_row(
            dendro_date,
            bounded=bounded,
            legacy_historical_years=legacy_historical_years,
            age_type=age_type,
            interval=interval,
            uncertainty=uncertainty,
            relation_identity=_analysis_entity_relation_identity(
                analysis_entity_id,
                physical_sample_id_by_analysis_entity_id=relations.physical_sample_by_analysis_entity,
                sample_group_id_by_physical_sample_id=relations.sample_group_by_physical_sample,
                dataset_id_by_analysis_entity_id=relations.dataset_by_analysis_entity,
            ),
        )
        uncertainty_id = optional_sead_identifier(
            dendro_date.get("dating_uncertainty_id")
        )
        uncertainty_missing = (
            uncertainty_id is not None
            and uncertainty_id not in lookups.uncertainty_by_id
        )
        if uncertainty_missing:
            projected["uncertainty_reference_status"] = "source_reference_not_found"
        if bounded and (
            uncertainty_missing
            or sead_dendro_is_open_ended(uncertainty.get("label"))
            or sead_dendro_unknown_single_bound(projected)
        ):
            interval = None
            projected["time_start_bp"] = None
            projected["time_end_bp"] = None
        dendro_date_rows_by_site.setdefault(site_id, []).append(projected)
        if (
            interval is not None
            and sead_interval_is_canonical(interval)
            and not uncertainty_missing
            and not sead_dendro_is_open_ended(uncertainty.get("label"))
            and not sead_dendro_unknown_single_bound(projected)
        ):
            numeric_dating_intervals_by_site.setdefault(site_id, []).append(interval)
    for relative_date in source.relative_dates:
        analysis_entity_id = required_sead_identifier(
            relative_date.get("analysis_entity_id")
        )
        relative_date_id = required_sead_identifier(
            relative_date.get("relative_date_id")
        )
        site_id = relations.site_by_analysis_entity.get(analysis_entity_id, 0)
        if site_id and relative_date_id:
            relative_date_ids_by_site.setdefault(site_id, set()).add(relative_date_id)
            relative_age_id = optional_sead_identifier(
                relative_date.get("relative_age_id")
            )
            if relative_age_id:
                site_ids_by_relative_age_id.setdefault(relative_age_id, set()).add(
                    site_id
                )
            relative_period_rows_by_site.setdefault(site_id, []).append(
                _build_relative_period_row(
                    relative_date,
                    site_id=site_id,
                    bounded=bounded,
                    legacy_historical_years=legacy_historical_years,
                    relative_age=lookup_optional_reference(
                        lookups.relative_age_by_id,
                        relative_date.get("relative_age_id"),
                        {},
                    ),
                    method=lookup_optional_reference(
                        lookups.method_by_id, relative_date.get("method_id"), {}
                    ),
                    uncertainty=lookup_optional_reference(
                        lookups.uncertainty_by_id,
                        relative_date.get("dating_uncertainty_id"),
                        {},
                    ),
                    relation_identity=_analysis_entity_relation_identity(
                        analysis_entity_id,
                        physical_sample_id_by_analysis_entity_id=relations.physical_sample_by_analysis_entity,
                        sample_group_id_by_physical_sample_id=relations.sample_group_by_physical_sample,
                        dataset_id_by_analysis_entity_id=relations.dataset_by_analysis_entity,
                    ),
                )
            )
    classes = {
        required_sead_identifier(row.get("value_class_id")): row
        for row in source.dating_value_classes
    }
    parents = {
        required_sead_identifier(row.get("analysis_value_id")): row
        for row in source.analysis_values
        if {"value_class_id", "analysis_value", "is_uncertain"} <= row.keys()
    }
    held_dating_parent_rows_by_site: dict[int, list[Row]] = {}
    for unpaired_parent in source.unpaired_dating_values:
        entity_id = required_sead_identifier(unpaired_parent.get("analysis_entity_id"))
        held_site_id = relations.site_by_analysis_entity.get(entity_id)
        if held_site_id is not None:
            parent_context = dating_parent_evidence(
                unpaired_parent, classes.get(15, {})
            )
            held_dating_parent_rows_by_site.setdefault(held_site_id, []).append(
                {
                    **parent_context,
                    "disposition": "unsuccessful_suggestion_without_range",
                }
            )
    for dating_range in source.dating_ranges:
        analysis_value_id = required_sead_identifier(
            dating_range.get("analysis_value_id")
        )
        analysis_entity_id = relations.analysis_entity_by_analysis_value.get(
            analysis_value_id, 0
        )
        site_id = relations.site_by_analysis_entity.get(analysis_entity_id, 0)
        age_type = lookup_optional_reference(
            lookups.age_type_by_id, dating_range.get("age_type_id"), ""
        )
        uncertainty_id = optional_sead_identifier(
            dating_range.get("dating_uncertainty_id")
        )
        uncertainty = lookup_optional_reference(
            lookups.uncertainty_by_id, uncertainty_id, {}
        )
        checked_range = dict(dating_range)
        checked_range["uncertainty_label"] = uncertainty.get("label", "")
        parent = parents.get(analysis_value_id)
        if site_id and parent is not None:
            class_id = optional_sead_identifier(parent.get("value_class_id"))
            checked_range["dating_parent"] = dating_parent_evidence(
                parent, classes.get(class_id, {}) if class_id is not None else {}
            )
        if uncertainty_id is not None:
            checked_range["uncertainty_reference_status"] = (
                "source_reference_resolved"
                if uncertainty_id in lookups.uncertainty_by_id
                else "source_reference_not_found"
            )
        reason = dating_parent_interval_refusal(checked_range) or (
            sead_dating_uncertainty_reason(checked_range) if source_limits else None
        )
        interval = sead_dating_interval(
            dating_range,
            age_type=age_type,
            bounded=bounded,
            legacy_historical_years=legacy_historical_years,
        )
        if (not site_id or interval is None) and reason is None:
            interval = _relative_interval_from_range(
                dating_range,
                age_type=age_type,
                bounded=bounded,
            )
        if reason is not None:
            interval = None
        if site_id:
            projected = _build_dating_range_row(
                dating_range,
                bounded=bounded,
                legacy_historical_years=legacy_historical_years,
                age_type=age_type,
                age_type_description=lookup_optional_reference(
                    lookups.age_type_description_by_id,
                    dating_range.get("age_type_id"),
                    "",
                ),
                uncertainty=lookup_optional_reference(
                    lookups.uncertainty_by_id,
                    dating_range.get("dating_uncertainty_id"),
                    {},
                ),
                relation_identity=_analysis_entity_relation_identity(
                    analysis_entity_id,
                    physical_sample_id_by_analysis_entity_id=relations.physical_sample_by_analysis_entity,
                    sample_group_id_by_physical_sample_id=relations.sample_group_by_physical_sample,
                    dataset_id_by_analysis_entity_id=relations.dataset_by_analysis_entity,
                ),
            )
            if "dating_parent" in checked_range:
                projected["dating_parent"] = checked_range["dating_parent"]
                projected["source_endpoint_uncertainty"] = dating_endpoint_uncertainty(
                    dating_range
                )
            if source_limits and uncertainty_id is not None:
                projected["uncertainty_reference_status"] = checked_range[
                    "uncertainty_reference_status"
                ]
            if reason is not None:
                projected["time_start_bp"] = None
                projected["time_end_bp"] = None
            dating_range_rows_by_site.setdefault(site_id, []).append(projected)
        if site_id and interval is not None and sead_interval_is_canonical(interval):
            numeric_dating_intervals_by_site.setdefault(site_id, []).append(interval)
        if site_id:
            dating_range_counts_by_site[site_id] = (
                dating_range_counts_by_site.get(site_id, 0) + 1
            )
    for relative_rows in relative_period_rows_by_site.values():
        for row in relative_rows:
            interval = normalize_bp_interval(
                parse_optional_int(row.get("time_start_bp")),
                parse_optional_int(row.get("time_end_bp")),
            )
            site_id = required_sead_identifier(row.get("site_id"))
            if (
                site_id
                and interval is not None
                and sead_interval_is_canonical(interval)
            ):
                contextual_period_intervals_by_site.setdefault(site_id, []).append(
                    interval
                )
    return SeadChronologyProjection(
        relative_date_ids_by_site=relative_date_ids_by_site,
        site_ids_by_relative_age_id=site_ids_by_relative_age_id,
        dating_range_counts_by_site=dating_range_counts_by_site,
        numeric_dating_intervals_by_site=numeric_dating_intervals_by_site,
        contextual_period_intervals_by_site=contextual_period_intervals_by_site,
        relative_period_rows_by_site=relative_period_rows_by_site,
        dating_range_rows_by_site=dating_range_rows_by_site,
        analysis_entity_age_rows_by_site=analysis_entity_age_rows_by_site,
        geochronology_rows_by_site=geochronology_rows_by_site,
        dendro_date_rows_by_site=dendro_date_rows_by_site,
        held_dating_parent_rows_by_site=held_dating_parent_rows_by_site,
    )


__all__ = ["SeadChronologyProjection", "project_site_chronology"]
