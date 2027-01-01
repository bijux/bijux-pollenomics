"""Refresh repository-derived fields on persisted SEAD site rows."""

from __future__ import annotations

from bijux_pollenomics.core.text import clean_optional_text

from .chronology_records import (
    _dendro_date_interval,
    _geochronology_interval,
)
from .dating_parents import dating_parent_interval_refusal
from .temporal import (
    _normalize_optional_interval,
    _normalized_period_labels,
    _reconciled_period_label,
    _relative_interval_from_range,
    _uncertainty_labels,
    merge_sead_intervals,
    relative_age_bounds_status,
    relative_period_source_interval,
    require_source_limit_epoch,
    sead_dating_interval,
    sead_dating_uncertainty_reason,
    sead_dendro_is_open_ended,
    sead_dendro_uncertainty_reference_reason,
    sead_dendro_unknown_single_bound,
    sead_historical_label_is_unsupported,
    sead_interval_is_canonical,
    sead_relative_label_has_trailing_marker,
    sead_year_loses_integer_precision,
)
from .values import parse_optional_int, parse_required_int


def _dict_rows(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def refresh_sead_repository_rows(
    rows: list[dict[str, object]],
    *,
    bounded: bool = False,
    source_limits: bool = False,
    legacy_historical_years: bool = False,
) -> None:
    """Backfill repository-owned derived SEAD fields from checked-in linked rows."""
    require_source_limit_epoch(bounded=bounded, source_limits=source_limits)
    for row in rows:
        relative_rows = _dict_rows(row.get("relative_period_rows"))
        dating_rows = _dict_rows(row.get("dating_range_rows"))
        entity_age_rows = _dict_rows(row.get("analysis_entity_age_rows"))
        geochronology_rows = _dict_rows(row.get("geochronology_rows"))
        dendro_date_rows = _dict_rows(row.get("dendro_date_rows"))
        bibliography_rows = _dict_rows(row.get("bibliography_rows"))
        numeric_intervals: list[tuple[int, int]] = []
        for dating_row in dating_rows:
            interval = sead_dating_interval(
                dating_row,
                age_type=clean_optional_text(dating_row.get("age_type")),
                bounded=bounded,
                legacy_historical_years=legacy_historical_years,
            ) or _relative_interval_from_range(
                dating_row,
                age_type=clean_optional_text(dating_row.get("age_type")),
                bounded=bounded,
            )
            if dating_parent_interval_refusal(dating_row) is not None or (
                source_limits and sead_dating_uncertainty_reason(dating_row) is not None
            ):
                interval = None
            dating_row["time_start_bp"] = interval[0] if interval is not None else None
            dating_row["time_end_bp"] = interval[1] if interval is not None else None
            if interval is not None and sead_interval_is_canonical(interval):
                numeric_intervals.append(interval)
        for entity_age_row in entity_age_rows:
            # Source entity ages lack an admitted BP basis in this inventory.
            entity_age_row["time_start_bp"] = None
            entity_age_row["time_end_bp"] = None
        for geochronology_row in geochronology_rows:
            interval = _geochronology_interval(geochronology_row, bounded=bounded)
            geochronology_row["time_start_bp"] = (
                interval[0] if interval is not None else None
            )
            geochronology_row["time_end_bp"] = (
                interval[1] if interval is not None else None
            )
            # Geochronology retains source-unit bounds but lacks an admitted
            # calibration basis for the calendar-BP site envelope.
        for dendro_date_row in dendro_date_rows:
            interval = _dendro_date_interval(
                dendro_date_row,
                age_type=clean_optional_text(dendro_date_row.get("age_type")),
                bounded=bounded,
                legacy_historical_years=legacy_historical_years,
            )
            if bounded and (
                sead_dendro_uncertainty_reference_reason(dendro_date_row) is not None
                or sead_dendro_is_open_ended(dendro_date_row.get("uncertainty_label"))
                or sead_dendro_unknown_single_bound(dendro_date_row)
            ):
                interval = None
            dendro_date_row["time_start_bp"] = (
                interval[0] if interval is not None else None
            )
            dendro_date_row["time_end_bp"] = (
                interval[1] if interval is not None else None
            )
            if (
                interval is not None
                and sead_interval_is_canonical(interval)
                and sead_dendro_uncertainty_reference_reason(dendro_date_row) is None
                and not sead_dendro_is_open_ended(
                    dendro_date_row.get("uncertainty_label")
                )
                and not sead_dendro_unknown_single_bound(dendro_date_row)
            ):
                numeric_intervals.append(interval)
        contextual_intervals: list[tuple[int, int]] = []
        for relative_row in relative_rows:
            label = clean_optional_text(relative_row.get("relative_age_label"))
            reconciled_label = _reconciled_period_label(relative_row)
            if reconciled_label:
                relative_row["normalized_period_label"] = reconciled_label
            status = relative_row.get("source_age_bounds_status")
            bounds = relative_row.get("source_age_bounds")
            has_source = (
                "source_age_bounds_status" in relative_row
                or "source_age_bounds" in relative_row
            )
            if has_source:
                if not isinstance(bounds, dict):
                    raise ValueError(
                        "SEAD relative age bounds status differs from source"
                    )
                current_status = relative_age_bounds_status(bounds)
                if status != current_status and not (
                    status == "calendar"
                    and current_status
                    in {"calendar_partial", "calendar_order_conflict"}
                ):
                    raise ValueError(
                        "SEAD relative age bounds status differs from source"
                    )
                relative_row["source_age_bounds_status"] = current_status
                interval, interval_source = relative_period_source_interval(
                    bounds,
                    current_status,
                    label,
                    bounded=bounded,
                    legacy_historical_years=legacy_historical_years,
                )
            else:
                # Cached endpoints without native bounds are retained only as
                # legacy projections; they do not authenticate source support.
                start = parse_optional_int(relative_row.get("time_start_bp"))
                end = parse_optional_int(relative_row.get("time_end_bp"))
                fractional_cache = bounded and any(
                    sead_year_loses_integer_precision(relative_row.get(field))
                    for field in ("time_start_bp", "time_end_bp")
                )
                if fractional_cache:
                    relative_row["unresolved_cached_time_bounds"] = {
                        field: relative_row.get(field)
                        for field in ("time_start_bp", "time_end_bp")
                    }
                if bounded and "unresolved_cached_time_bounds" in relative_row:
                    # Cached projections are not native source bounds. Keep their
                    # original values without manufacturing integer support.
                    interval, interval_source = None, "unresolved"
                elif (
                    not sead_relative_label_has_trailing_marker(label)
                    and (
                        legacy_historical_years
                        or not sead_historical_label_is_unsupported(label)
                    )
                    and start is not None
                    and end is not None
                ):
                    interval = _normalize_optional_interval(start, end)
                    interval_source = (
                        clean_optional_text(relative_row.get("interval_source"))
                        or "legacy_unverified"
                    )
                elif start is None and end is None:
                    interval, interval_source = relative_period_source_interval(
                        {},
                        "missing",
                        label,
                        legacy_historical_years=legacy_historical_years,
                    )
                else:
                    interval, interval_source = None, "unresolved"
            relative_row["interval_source"] = interval_source
            relative_row["time_start_bp"] = (
                interval[0] if interval is not None else None
            )
            relative_row["time_end_bp"] = interval[1] if interval is not None else None
            if interval is not None and sead_interval_is_canonical(interval):
                contextual_intervals.append(interval)
        numeric_time_interval = merge_sead_intervals(numeric_intervals)
        contextual_time_interval = merge_sead_intervals(contextual_intervals)
        time_interval = numeric_time_interval or contextual_time_interval
        row["relative_date_count"] = len(relative_rows)
        row["dating_range_count"] = len(dating_rows)
        row["analysis_entity_age_count"] = len(entity_age_rows)
        row["geochronology_count"] = len(geochronology_rows)
        row["dendro_date_count"] = len(dendro_date_rows)
        row["reference_count"] = max(
            parse_required_int(row.get("reference_count")),
            len(bibliography_rows),
        )
        row["time_start_bp"] = time_interval[0] if time_interval is not None else None
        row["time_end_bp"] = time_interval[1] if time_interval is not None else None
        row["numeric_time_start_bp"] = (
            numeric_time_interval[0] if numeric_time_interval is not None else None
        )
        row["numeric_time_end_bp"] = (
            numeric_time_interval[1] if numeric_time_interval is not None else None
        )
        row["contextual_time_start_bp"] = (
            contextual_time_interval[0]
            if contextual_time_interval is not None
            else None
        )
        row["contextual_time_end_bp"] = (
            contextual_time_interval[1]
            if contextual_time_interval is not None
            else None
        )
        row["temporal_summary"] = {
            "relative_period_count": len(relative_rows),
            "dating_range_count": len(dating_rows),
            "analysis_entity_age_count": len(entity_age_rows),
            "geochronology_count": len(geochronology_rows),
            "dendro_date_count": len(dendro_date_rows),
            "bibliography_count": len(bibliography_rows),
            "time_start_bp": row["time_start_bp"],
            "time_end_bp": row["time_end_bp"],
            "numeric_time_start_bp": row["numeric_time_start_bp"],
            "numeric_time_end_bp": row["numeric_time_end_bp"],
            "contextual_time_start_bp": row["contextual_time_start_bp"],
            "contextual_time_end_bp": row["contextual_time_end_bp"],
            "normalized_period_labels": _normalized_period_labels(relative_rows),
            "uncertainty_labels": _uncertainty_labels(
                relative_rows,
                dating_rows,
                entity_age_rows,
                geochronology_rows,
                dendro_date_rows,
            ),
        }


__all__ = ["refresh_sead_repository_rows"]
