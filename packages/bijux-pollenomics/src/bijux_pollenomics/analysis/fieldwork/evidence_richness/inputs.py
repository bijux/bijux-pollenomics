"""Governed lake and context evidence readers."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path

from bijux_pollenomics.collection.contracts.cardinality import (
    require_nonnegative_count,
    resolve_declared_count,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    ContextOccurrenceSupport,
)
from bijux_pollenomics.collection.sources.neotoma.client import _unique_json_members
from bijux_pollenomics.collection.sources.neotoma.flat_site_precision import (
    check_flat_site_identity_tokens,
)
from bijux_pollenomics.collection.sources.raa.inventory import (
    decode_source_object,
    source_features,
)
from bijux_pollenomics.collection.spatial.representative_points import (
    geometry_to_representative_point,
)
from bijux_pollenomics.core.geospatial.geojson import parse_polygon

from ..candidate_accounting import LakeRow
from ..source_qualification import (
    SourceFloat,
    geometry_coordinate_refusal,
    qualify_point_geometry,
    qualify_svar_area,
    source_country_disposition,
)
from ..svar_ownership import native_owner_text
from ..svar_surface_distance import prepare_surface_screen
from .candidates import (
    _build_lake_token,
    _clean_lake_name_display,
    _lake_name_key,
)
from .models import (
    _DensityCell,
    _SvarLakeRecord,
)
from .temporal import (
    _optional_int,
)

__all__ = []


def _decode_occurrence_supports(
    properties: dict[str, object], *, context: str
) -> tuple[ContextOccurrenceSupport, ...] | None:
    if "occurrence_supports" not in properties:
        return None
    raw = properties["occurrence_supports"]
    if not isinstance(raw, list):
        raise ValueError(f"{context} occurrence_supports must be a list")
    aggregate = properties.get("temporal_semantics")
    if aggregate is not None and not isinstance(aggregate, dict):
        raise ValueError(f"{context} temporal_semantics must be a dictionary or null")
    supports: list[ContextOccurrenceSupport] = []
    identifiers: set[str] = set()
    for index, row in enumerate(raw):
        prefix = f"{context} occurrence_supports[{index}]"
        if not isinstance(row, dict) or set(row) != {
            "support_id",
            "time_start_bp",
            "time_end_bp",
            "temporal_semantics",
        }:
            raise ValueError(f"{prefix} requires the complete component fields")
        support_id = row["support_id"]
        if not isinstance(support_id, str) or not support_id.strip():
            raise ValueError(f"{prefix} requires a nonblank support_id")
        if support_id in identifiers:
            raise ValueError(f"{prefix} has duplicate support_id {support_id!r}")
        start, end = row["time_start_bp"], row["time_end_bp"]
        if any(
            value is not None
            and (isinstance(value, bool) or not isinstance(value, int))
            for value in (start, end)
        ):
            raise ValueError(f"{prefix} endpoints must be integers or null")
        semantics = row["temporal_semantics"]
        if not isinstance(semantics, dict):
            raise ValueError(f"{prefix} temporal_semantics must be a dictionary")
        supports.append(ContextOccurrenceSupport(support_id, start, end, semantics))
        identifiers.add(support_id)
    return tuple(supports)


def _load_sweden_pollen_points(
    context_root: Path,
    *,
    coordinate_refusals: Counter[str] | None = None,
    source_inventory: Counter[str] | None = None,
    source_digests: list[str] | None = None,
) -> tuple[ContextPointRecord, ...]:
    paths = (
        context_root / "neotoma" / "normalized" / "nordic_pollen_sites.geojson",
        context_root
        / "landclim"
        / "normalized"
        / "nordic_pollen_site_sequences.geojson",
    )
    records: list[ContextPointRecord] = []
    for path in paths:
        records.extend(
            _load_sweden_context_points(
                path,
                country="Sweden",
                coordinate_refusals=coordinate_refusals,
                source_inventory=source_inventory,
                source_digests=source_digests,
            )
        )
    return tuple(records)


def _load_sweden_context_points(
    path: Path,
    *,
    country: str,
    coordinate_refusals: Counter[str] | None = None,
    source_inventory: Counter[str] | None = None,
    source_digests: list[str] | None = None,
) -> tuple[ContextPointRecord, ...]:
    if not path.exists():
        return ()
    source_bytes = path.read_bytes()
    if source_digests is not None:
        source_digests.append(hashlib.sha256(source_bytes).hexdigest())
    payload = json.loads(source_bytes)
    features = payload.get("features", [])
    records: list[ContextPointRecord] = []
    for feature in features:
        disposition = source_country_disposition(feature, country)
        if disposition is not None:
            if source_inventory is not None:
                source_inventory[disposition] += 1
            continue
        assert isinstance(feature, dict)
        properties = feature["properties"]
        assert isinstance(properties, dict)
        geometry = feature.get("geometry", {})
        point, coordinate_reason = qualify_point_geometry(geometry)
        if point is None:
            if coordinate_refusals is not None:
                assert coordinate_reason is not None
                coordinate_refusals[coordinate_reason] += 1
            continue
        longitude, latitude = point
        popup_rows = tuple(
            (
                str(item.get("label", "")),
                str(item.get("value", "")),
            )
            for item in properties.get("popup_rows", [])
            if isinstance(item, dict)
        )
        records.append(
            ContextPointRecord(
                source=str(properties.get("source", "")),
                layer_key=str(properties.get("layer_key", "")),
                layer_label=str(properties.get("layer_label", "")),
                category=str(properties.get("category", "")),
                country=str(properties.get("country", "")),
                record_id=str(properties.get("record_id", "")),
                name=str(properties.get("name", "")),
                latitude=float(latitude),
                longitude=float(longitude),
                geometry_type=str(properties.get("geometry_type", "Point")),
                subtitle=str(properties.get("subtitle", "")),
                description=str(properties.get("description", "")),
                source_url=str(properties.get("source_url", "")),
                record_count=resolve_declared_count(
                    properties,
                    "record_count",
                    field=f"{path.name} context feature record_count",
                    absent_default=1,
                ),
                popup_rows=popup_rows,
                time_start_bp=_optional_int(properties.get("time_start_bp")),
                time_end_bp=_optional_int(properties.get("time_end_bp")),
                time_mean_bp=_optional_int(properties.get("time_mean_bp")),
                time_label=str(properties.get("time_label", "")),
                temporal_semantics=properties.get("temporal_semantics")
                if isinstance(properties.get("temporal_semantics"), dict)
                else None,
                occurrence_supports=_decode_occurrence_supports(
                    properties,
                    context=f"{path.name} context feature {properties.get('record_id')!r}",
                ),
            )
        )
    return tuple(records)


def _load_sweden_density_cells(
    path: Path, *, source_bytes: bytes | None = None
) -> tuple[_DensityCell, ...]:
    if source_bytes is None and not path.exists():
        return ()
    payload = decode_source_object(
        source_bytes.decode("utf-8")
        if source_bytes is not None
        else path.read_text(encoding="utf-8")
    )
    cells: list[_DensityCell] = []
    seen: set[tuple[float, float, float, float]] = set()
    for feature in source_features(payload):
        geometry = feature.get("geometry", {})
        properties = feature.get("properties", {})
        if not isinstance(geometry, dict) or not isinstance(properties, dict):
            raise ValueError("RAÄ density source cell is malformed")
        if geometry.get("type") != "Polygon" or geometry_coordinate_refusal(geometry):
            raise ValueError("RAÄ density source cell geometry is invalid")
        polygon = parse_polygon(geometry.get("coordinates"))
        if polygon is None or len(polygon) != 1:
            raise ValueError("RAÄ density source cell geometry is invalid")
        source_rings = geometry["coordinates"]
        if not isinstance(source_rings, list) or any(
            not isinstance(position, list) or len(position) != 2
            for position in source_rings[0]
        ):
            raise ValueError("RAÄ density source cell coordinate axes are invalid")
        ring = polygon[0]
        if len(ring) != 5 or ring[0] != ring[-1] or len(set(ring[:-1])) != 4:
            raise ValueError("RAÄ density source cell geometry is invalid")
        longitudes, latitudes = {p[0] for p in ring[:-1]}, {p[1] for p in ring[:-1]}
        if (
            len(longitudes) != 2
            or len(latitudes) != 2
            or max(longitudes) - min(longitudes) >= 180
            or any(
                (a[0] == b[0]) == (a[1] == b[1])
                for a, b in zip(ring, ring[1:], strict=False)
            )
        ):
            raise ValueError("RAÄ density source cell geometry is invalid")
        key = (min(longitudes), min(latitudes), max(longitudes), max(latitudes))
        if key in seen:
            raise ValueError("RAÄ density source cell geometry is duplicated")
        seen.add(key)
        west, south, east, north = key
        cells.append(
            _DensityCell(
                min_latitude=south,
                max_latitude=north,
                min_longitude=west,
                max_longitude=east,
                count=require_nonnegative_count(
                    properties.get("count"),
                    field=f"{path.name} density cell count",
                ),
            )
        )
    return tuple(cells)


def _load_sweden_svar_lakes(
    path: Path,
    *,
    include_unnamed: bool = False,
    coordinate_refusals: Counter[str] | None = None,
) -> tuple[_SvarLakeRecord, ...]:
    if not path.exists():
        return ()
    payload = json.loads(path.read_text(encoding="utf-8"), parse_float=SourceFloat)
    features = payload.get("features", [])
    lakes: list[_SvarLakeRecord] = []
    polygon_lakes: list[tuple[LakeRow, _SvarLakeRecord]] = []
    for feature in features:
        if not isinstance(feature, dict):
            if coordinate_refusals is not None:
                coordinate_refusals["source_owner_unavailable"] += 1
            continue
        properties = feature.get("properties", {})
        raw_country = (
            properties.get("country") if isinstance(properties, dict) else None
        )
        country = raw_country.strip() if isinstance(raw_country, str) else ""
        if country and country not in {"SE", "Sweden"}:
            continue
        geometry = feature.get("geometry", {})
        coordinate_reason = geometry_coordinate_refusal(geometry)
        if coordinate_reason:
            if coordinate_refusals is not None:
                coordinate_refusals[coordinate_reason] += 1
            continue
        if not isinstance(properties, dict):
            if coordinate_refusals is not None:
                coordinate_refusals["source_owner_unavailable"] += 1
            continue
        if not country:
            if coordinate_refusals is not None:
                coordinate_refusals["source_owner_unavailable"] += 1
            continue
        representative_point = geometry_to_representative_point(geometry)
        if representative_point is None:
            if coordinate_refusals is not None:
                coordinate_refusals["unavailable_projected_geometry"] += 1
            continue
        longitude, latitude, geometry_type = representative_point
        lake_name = next(
            (
                value.strip()
                for value in (
                    properties.get("name"),
                    properties.get("register_name"),
                    properties.get("water_name"),
                    properties.get("fallback_name"),
                )
                if isinstance(value, str) and value.strip()
            ),
            "",
        )
        if not lake_name and not include_unnamed:
            continue
        cleaned_name = _clean_lake_name_display(lake_name)
        name_key = _lake_name_key(cleaned_name)
        if not name_key and not include_unnamed:
            continue
        area_km2, area_status = qualify_svar_area(
            properties.get("area_km2"), properties.get("area_unit")
        )
        lake = _SvarLakeRecord(
            lake_name=cleaned_name,
            lake_label=cleaned_name,
            lake_token=_build_lake_token(
                cleaned_name,
                latitude=float(latitude),
                longitude=float(longitude),
            ),
            name_key=name_key,
            latitude=round(float(latitude), 6),
            longitude=round(float(longitude), 6),
            source_url=str(properties.get("source_url", "")).strip(),
            lake_registry_id=native_owner_text(properties.get("sjoid")),
            lake_registry_uuid=native_owner_text(properties.get("sj_uuid")),
            lake_water_identity=str(properties.get("sj_vatten_id", "")).strip(),
            lake_name_status=str(properties.get("lake_name_status", "")).strip(),
            lake_area_km2=area_km2,
            lake_area_status=area_status,
            coordinate_resolution_method=(
                "svar_source_point"
                if geometry_type == "Point"
                else "svar_polygon_representative_point"
            ),
            lake_sampling_readiness_posture=str(
                properties.get("sampling_readiness_posture", "site_review_required")
            ).strip(),
            lake_sampling_missing_inputs=tuple(
                str(value).strip()
                for value in properties.get("sampling_missing_inputs", [])
                if str(value).strip()
            )
            if isinstance(properties.get("sampling_missing_inputs"), list)
            else (),
        )
        if geometry_type == "Point":
            lakes.append(lake)
        else:
            polygon_lakes.append(
                (
                    {
                        "lake_id": lake.lake_registry_id,
                        "name_key": lake.name_key,
                        "latitude": lake.latitude,
                        "longitude": lake.longitude,
                        "source_geometry_type": geometry_type,
                        "feature": feature,
                        "properties": properties,
                    },
                    lake,
                )
            )
    if polygon_lakes:
        screen = prepare_surface_screen([row for row, _ in polygon_lakes])
        if coordinate_refusals is not None:
            coordinate_refusals.update(screen.refusals)
        for row, lake in polygon_lakes:
            anchor = screen.locations.get(id(row))
            if anchor is None:
                continue
            longitude, latitude = anchor
            lakes.append(
                replace(
                    lake,
                    longitude=longitude,
                    latitude=latitude,
                    lake_token=_build_lake_token(
                        lake.lake_name, latitude=latitude, longitude=longitude
                    ),
                )
            )
    return tuple(
        sorted(lakes, key=lambda lake: (lake.lake_name, lake.latitude, lake.longitude))
    )


def _load_sweden_neotoma_position_notes(context_root: Path) -> dict[str, str]:
    """Read reported notes under each authenticated native site identity."""
    path = context_root / "neotoma" / "raw" / "neotoma_pollen_sites.json"
    if not path.exists():
        return {}
    content = path.read_text(encoding="utf-8")
    payload = json.loads(content, object_pairs_hook=_unique_json_members)
    check_flat_site_identity_tokens(content, payload)
    rows = payload.get("rows", [])
    if not isinstance(rows, list):
        return {}
    notes: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        site_id = str(row.get("siteid", "")).strip()
        note = row.get("notes")
        if site_id and isinstance(note, str) and note.strip():
            notes[site_id] = note
    return notes


def _load_review_payload(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}
