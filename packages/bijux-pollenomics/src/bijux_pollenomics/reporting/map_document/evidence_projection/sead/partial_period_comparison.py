"""Compare retained and reconciled SEAD site chronology without publishing it."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.exports.context_points import context_points_geojson
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
    normalize_sead_rows,
)
from bijux_pollenomics.reporting.context.points.external import (
    build_external_point_layer,
)
from bijux_pollenomics.reporting.context.time import validate_feature_collection
from bijux_pollenomics.reporting.map_document.temporal_admission import (
    feature_temporal_admission,
)


def _declared_interval_disposition(
    retained: Mapping[str, object], reconciled: Mapping[str, object]
) -> str:
    """Describe the declared envelopes, without claiming filter admission."""
    if "refused" in (retained["admission"], reconciled["admission"]):
        return "incomparable"
    before = retained["declared_interval_bp"]
    after = reconciled["declared_interval_bp"]
    if before == [None, None]:
        return "unavailable" if after == [None, None] else "introduced"
    if after == [None, None]:
        return "withdrawn"
    return "unchanged" if before == after else "changed"


def compare_partial_period_sites(
    cache: Mapping[str, Any],
    retained_sites: dict[str, object],
    reconciliation: Mapping[str, Any],
    country_boundaries: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    """Compare selected site projections; callers own input and rights validation.

    The reconciled view substitutes only site envelopes in a copied refreshed
    cache. It is a diagnostic, not a publication or evidence admission.
    """
    if (
        reconciliation.get("schema_version")
        != "sead-source-bound-partial-period-reconciliation.v1"
    ):
        raise ValueError("SEAD partial-period reconciliation schema differs")
    changes = reconciliation.get("sites")
    cache_rows = cache.get("rows")
    if (
        not isinstance(changes, list)
        or type(reconciliation.get("site_count")) is not int
        or reconciliation["site_count"] != len(changes)
        or not isinstance(cache_rows, list)
        or type(cache.get("row_count")) is not int
        or cache.get("row_count") != len(cache_rows)
        or cache.get("source") != "SEAD"
    ):
        raise ValueError("SEAD partial-period site roster differs")
    by_id: dict[int, dict[str, Any]] = {}
    for change in changes:
        if not isinstance(change, dict) or type(change.get("site_id")) is not int:
            raise ValueError("SEAD partial-period site identity differs")
        site_id = change["site_id"]
        if (
            site_id <= 0
            or site_id in by_id
            or not isinstance(change.get("site_uuid"), str)
            or not change["site_uuid"].strip()
        ):
            raise ValueError("SEAD partial-period site identity differs")
        for key in ("previous", "refreshed_baseline", "revised"):
            bounds = change.get(key)
            if (
                not isinstance(bounds, list)
                or len(bounds) != 2
                or not (
                    bounds == [None, None]
                    or (
                        all(type(x) is int and x >= 0 for x in bounds)
                        and bounds[0] <= bounds[1]
                    )
                )
            ):
                raise ValueError("SEAD partial-period site bounds differ")
        by_id[site_id] = change
    if not by_id:
        return {
            "sites": [],
            "scope": "diagnostic only; caller validates source custody and rights",
        }
    rows = deepcopy(cache_rows)
    if any(
        not isinstance(row, dict) or type(row.get("site_id")) is not int for row in rows
    ):
        raise ValueError("SEAD partial-period cache identity differs")
    if len({row["site_id"] for row in rows}) != len(rows):
        raise ValueError("SEAD partial-period cache identity differs")
    # The reconciliation's baseline belongs to the historical calendar policy.
    refresh_sead_repository_rows(rows, legacy_historical_years=True)
    selected = [row for row in rows if row["site_id"] in by_id]
    if len(selected) != len(by_id):
        raise ValueError("SEAD partial-period cache roster differs")
    for row in selected:
        change = by_id[row["site_id"]]
        if (
            row.get("site_uuid") != change["site_uuid"]
            or [row.get("time_start_bp"), row.get("time_end_bp")]
            != change["refreshed_baseline"]
        ):
            raise ValueError("SEAD partial-period refreshed site differs")
    retained_path = Path("nordic_environmental_sites.geojson")
    original_layer = build_external_point_layer(
        retained_sites, source_path=retained_path
    )
    original_features = original_layer["features"]
    if not isinstance(original_features, list):
        raise ValueError("SEAD partial-period retained site layer differs")
    raw_features = validate_feature_collection(
        retained_sites, source_path=retained_path
    )
    original: dict[str, dict[str, Any]] = {}
    declared_bounds: dict[str, list[object]] = {}
    for raw, feature in zip(raw_features, original_features, strict=True):
        key = feature.get("evidence_row_id")
        properties = raw.get("properties")
        if (
            not isinstance(key, str)
            or key in original
            or not isinstance(properties, Mapping)
            or str(properties.get("record_id", "")).strip() != key
        ):
            raise ValueError("SEAD partial-period retained site identity differs")
        original[key] = feature
        declared_bounds[key] = [
            properties.get("time_start_bp"),
            properties.get("time_end_bp"),
        ]

    def project(site_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        records = normalize_sead_rows(site_rows, country_boundaries)
        layer = build_external_point_layer(context_points_geojson(records))
        features = layer["features"]
        if not isinstance(features, list):
            raise ValueError("SEAD partial-period projected site layer differs")
        indexed = {feature["evidence_row_id"]: feature for feature in features}
        if len(indexed) != len(by_id) or set(indexed) != {str(x) for x in by_id}:
            raise ValueError("SEAD partial-period projected site roster differs")
        return indexed

    refreshed = project(selected)
    revised_rows = deepcopy(selected)
    for row in revised_rows:
        row["time_start_bp"], row["time_end_bp"] = by_id[row["site_id"]]["revised"]
    revised = project(revised_rows)

    def describe(feature: dict[str, Any], declared: list[object]) -> dict[str, object]:
        status, interval = feature_temporal_admission(feature)
        semantics = feature.get("temporal_semantics")
        return {
            "admission": status,
            "declared_interval_bp": declared,
            "interval_bp": list(interval) if interval is not None else None,
            "time_label": feature.get("time_label") if interval is not None else "",
            "summary_label": semantics.get("summary_label")
            if isinstance(semantics, dict)
            else None,
            "popup_rows": feature.get("popup_rows"),
        }

    output = []
    for site_id, change in sorted(by_id.items()):
        key = str(site_id)
        feature = original.get(key)
        if (
            feature is None
            or feature.get("site_uuid") != change["site_uuid"]
            or any(type(bound) is bool for bound in declared_bounds[key])
            or declared_bounds[key] != change["previous"]
        ):
            raise ValueError("SEAD partial-period retained site differs")
        for projected in (refreshed[key], revised[key]):
            if any(
                projected.get(field) != feature.get(field)
                for field in ("site_uuid", "country", "latitude", "longitude")
            ):
                raise ValueError("SEAD partial-period site geography differs")
        retained_description = describe(feature, declared_bounds[key])
        reconciled_description = describe(revised[key], change["revised"])
        output.append(
            {
                "site_id": site_id,
                "site_uuid": change["site_uuid"],
                "retained": retained_description,
                "refreshed": describe(refreshed[key], change["refreshed_baseline"]),
                "reconciled": reconciled_description,
                "declared_interval_disposition": _declared_interval_disposition(
                    retained_description, reconciled_description
                ),
            }
        )
    return {
        "sites": output,
        "scope": "diagnostic only; caller validates source custody and rights",
    }
