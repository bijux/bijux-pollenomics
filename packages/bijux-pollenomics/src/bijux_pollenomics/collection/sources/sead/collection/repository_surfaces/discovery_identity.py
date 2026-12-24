"""Reconcile Swedish discovery features to selected normalized source owners."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .discovery_payload import validate_discovery_payload
from .identity import (
    _csv_dict_rows,
    _identity_registry,
    _json_object,
    _required_site_uuid,
    _required_text,
)


def validate_discovery_surface_identities(
    *,
    root: Path,
    normalized_site_identities: Mapping[str, str],
    discovery_sites: Sequence[Mapping[str, Any]],
    features: Sequence[object],
) -> None:
    """Validate discovery identities against normalized and GeoJSON surfaces."""
    registry_identities = _identity_registry(
        discovery_sites,
        id_label="SEAD discovery site_id",
        uuid_label="SEAD discovery site_uuid",
    )
    discovery_csv_identities = _identity_registry(
        _csv_dict_rows(root / "derived" / "sweden_archaeology_site_discovery.csv"),
        id_label="SEAD discovery CSV site_id",
        uuid_label="SEAD discovery CSV site_uuid",
    )
    if registry_identities != discovery_csv_identities:
        raise ValueError("SEAD candidate discovery UUID registries differ")
    if any(
        normalized_site_identities.get(site_id) != site_uuid
        for site_id, site_uuid in registry_identities.items()
    ):
        raise ValueError("SEAD candidate discovery UUID differs from normalized site")
    swedish_sites = {
        _required_text(row.get("record_id"), "SEAD normalized site record_id")
        for row in _csv_dict_rows(
            root / "normalized" / "nordic_environmental_sites.csv"
        )
        if _required_text(row.get("country"), "SEAD normalized site country")
        == "Sweden"
    }
    if set(registry_identities) != swedish_sites:
        raise ValueError("SEAD candidate discovery site identities differ from source")
    source_sites = _feature_index(
        root / "normalized/nordic_environmental_sites.geojson"
    )
    source_temporal = _feature_index(
        root / "normalized/nordic_temporal_evidence.geojson"
    )
    expected: set[str] = set()
    temporal_owners: dict[str, str] = {}
    sites_with_temporal: set[str] = set()
    for row in _csv_dict_rows(root / "normalized" / "nordic_temporal_evidence.csv"):
        record_id = _required_text(row.get("record_id"), "SEAD temporal record_id")
        country = _required_text(row.get("country"), "SEAD temporal country")
        site_id = record_id.split(":", 1)[0]
        if country == "Sweden" and site_id in registry_identities:
            discovery_id = f"{record_id}:discovery"
            if discovery_id in expected:
                raise ValueError("SEAD candidate temporal record IDs repeat")
            expected.add(discovery_id)
            temporal_owners[discovery_id] = record_id
            sites_with_temporal.add(site_id)
    expected.update(
        f"{site_id}:unresolved:discovery"
        for site_id in registry_identities.keys() - sites_with_temporal
    )
    actual: set[str] = set()
    for feature in features:
        if not isinstance(feature, dict):
            raise ValueError(  # noqa: TRY004 - malformed contract payload
                "SEAD candidate discovery feature identity is invalid"
            )
        properties = feature.get("properties")
        if not isinstance(properties, dict):
            raise ValueError(  # noqa: TRY004 - malformed contract payload
                "SEAD candidate discovery feature identity is invalid"
            )
        record_id = _required_text(
            properties.get("record_id"), "SEAD discovery feature record_id"
        )
        site_id = record_id.split(":", 1)[0]
        site_uuid = _required_site_uuid(
            properties.get("site_uuid"), "SEAD discovery feature site_uuid"
        )
        if registry_identities.get(site_id) != site_uuid:
            raise ValueError("SEAD candidate discovery feature UUID differs")
        if record_id in actual:
            raise ValueError("SEAD candidate discovery feature IDs repeat")
        actual.add(record_id)
        site = source_sites.get(site_id)
        if site is None:
            raise ValueError("SEAD candidate discovery site source is missing")
        temporal = None
        if record_id in temporal_owners:
            temporal = source_temporal.get(temporal_owners[record_id])
            if temporal is None:
                raise ValueError("SEAD candidate discovery temporal source is missing")
        validate_discovery_payload(
            feature,
            site,
            temporal,
            site_id=site_id,
            fallback=record_id in expected and record_id not in temporal_owners,
        )
    if actual != expected:
        raise ValueError(
            "SEAD candidate discovery feature identities differ from source"
        )


def _feature_index(path: Path) -> dict[str, dict[str, Any]]:
    features = _json_object(path).get("features")
    if not isinstance(features, list):
        raise ValueError("SEAD candidate normalized features are invalid")
    indexed: dict[str, dict[str, Any]] = {}
    for feature in features:
        if not isinstance(feature, dict) or not isinstance(
            feature.get("properties"), dict
        ):
            raise ValueError("SEAD candidate normalized feature is invalid")
        record_id = _required_text(
            feature["properties"].get("record_id"), "SEAD normalized record_id"
        )
        if record_id in indexed:
            raise ValueError("SEAD candidate normalized record IDs repeat")
        indexed[record_id] = feature
    return indexed
