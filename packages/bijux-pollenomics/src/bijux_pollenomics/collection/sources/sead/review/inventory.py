from __future__ import annotations

from collections.abc import Mapping, Sequence

from bijux_pollenomics.collection.contracts.models import ContextPointRecord


def site_uuid_for(row: Mapping[str, object]) -> str:
    """Return the required stable SEAD site identity for a review row."""
    site_uuid = row.get("site_uuid")
    if not isinstance(site_uuid, str) or not site_uuid.strip():
        raise ValueError("SEAD review row site_uuid is missing")
    return site_uuid.strip()


def validate_site_identities(rows: Sequence[Mapping[str, object]]) -> None:
    """Reject missing or ambiguous identities before publishing review rows."""
    site_ids: set[str] = set()
    site_uuids: set[str] = set()
    for row in rows:
        site_id = str(row.get("site_id", "")).strip()
        if not site_id:
            raise ValueError("SEAD review row site_id is missing")
        site_uuid = site_uuid_for(row)
        if site_id in site_ids:
            raise ValueError(f"SEAD review site_id is duplicated: {site_id}")
        if site_uuid in site_uuids:
            raise ValueError(f"SEAD review site_uuid is duplicated: {site_uuid}")
        site_ids.add(site_id)
        site_uuids.add(site_uuid)


def projected_review_population(
    captured: list[dict[str, object]], records: Sequence[ContextPointRecord]
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Partition captured sites using the normalized site collection."""
    validate_site_identities(captured)
    by_id = {str(row["site_id"]).strip(): row for row in captured}
    projected: set[str] = set()
    for record in records:
        site_id = record.record_id
        if record.source != "SEAD" or site_id not in by_id or site_id in projected:
            raise ValueError(f"SEAD projected site identity is invalid: {site_id}")
        source_uuids = [
            value for label, value in record.popup_rows if label == "Site UUID"
        ]
        if source_uuids and source_uuids != [site_uuid_for(by_id[site_id])]:
            raise ValueError(
                f"SEAD projected site UUID differs from capture: {site_id}"
            )
        projected.add(site_id)

    return [row for site_id, row in by_id.items() if site_id in projected], {
        "basis": "geographically_projected_sites",
        "captured_site_count": len(captured),
        "projected_site_count": len(projected),
        "excluded_site_uuids": sorted(
            site_uuid_for(by_id[site_id]) for site_id in by_id.keys() - projected
        ),
        "exclusion_disposition": "retained_in_capture_outside_projected_population",
    }


def inventory_summary(rows: list[dict[str, object]]) -> dict[str, int | str]:
    def sites_with_records(key: str) -> int:
        count = 0
        for row in rows:
            value = row.get(key)
            if isinstance(value, list) and value:
                count += 1
        return count

    def record_count(key: str) -> int:
        return sum(
            len(value) for row in rows if isinstance((value := row.get(key)), list)
        )

    numeric_interval_row_count = sum(
        1
        for row in rows
        if type(row.get("time_start_bp")) is int and type(row.get("time_end_bp")) is int
    )
    temporal_row_keys = (
        "dating_range_rows",
        "relative_period_rows",
        "analysis_entity_age_rows",
        "geochronology_rows",
        "dendro_date_rows",
    )
    dating_range_row_count = record_count("dating_range_rows")
    relative_period_row_count = record_count("relative_period_rows")
    analysis_entity_age_row_count = record_count("analysis_entity_age_rows")
    geochronology_row_count = record_count("geochronology_rows")
    dendro_date_row_count = record_count("dendro_date_rows")
    bibliography_row_count = record_count("bibliography_rows")
    site_inventory_only_row_count = sum(
        1 for row in rows if sead_row_capture_posture(row) == "site_inventory_only"
    )
    temporal_capture_posture = (
        "linked_chronology_captured"
        if any(
            count > 0
            for count in (
                numeric_interval_row_count,
                dating_range_row_count,
                relative_period_row_count,
                analysis_entity_age_row_count,
                geochronology_row_count,
                dendro_date_row_count,
            )
        )
        else "site_inventory_only"
    )
    return {
        "numeric_interval_row_count": numeric_interval_row_count,
        "dating_range_row_count": dating_range_row_count,
        "dating_range_site_count": sites_with_records("dating_range_rows"),
        "relative_period_row_count": relative_period_row_count,
        "relative_period_site_count": sites_with_records("relative_period_rows"),
        "analysis_entity_age_row_count": analysis_entity_age_row_count,
        "analysis_entity_age_site_count": sites_with_records(
            "analysis_entity_age_rows"
        ),
        "geochronology_row_count": geochronology_row_count,
        "geochronology_site_count": sites_with_records("geochronology_rows"),
        "dendro_date_row_count": dendro_date_row_count,
        "dendro_date_site_count": sites_with_records("dendro_date_rows"),
        "chronology_record_count": sum(record_count(key) for key in temporal_row_keys),
        "bibliography_row_count": bibliography_row_count,
        "bibliography_site_count": sites_with_records("bibliography_rows"),
        "unresolved_site_count": len(rows) - numeric_interval_row_count,
        "site_inventory_only_row_count": site_inventory_only_row_count,
        "temporal_capture_posture": temporal_capture_posture,
    }


def sead_row_capture_posture(row: dict[str, object]) -> str:
    has_temporal_rows = any(
        isinstance(row.get(key), list) and bool(row.get(key))
        for key in (
            "dating_range_rows",
            "relative_period_rows",
            "analysis_entity_age_rows",
            "geochronology_rows",
            "dendro_date_rows",
        )
    )
    has_bibliography = isinstance(row.get("bibliography_rows"), list) and bool(
        row.get("bibliography_rows")
    )
    if has_temporal_rows:
        return "linked_temporal_rows_captured"
    if has_bibliography:
        return "bibliography_only"
    return "site_inventory_only"
