from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
import hashlib
import json
import math
from pathlib import Path
from typing import TypedDict

from ...core import haversine_km
from .candidate_accounting import LakeRow, normalize_name, read_screened_registry
from .source_qualification import (
    SourceFloat,
    geometry_coordinate_refusal,
    qualify_point_geometry,
    qualify_svar_area,
    read_svar_area_literals,
    source_country_disposition,
)
from .svar_ownership import (
    SvarOwner,
    count_conflicting_locations,
    native_owner_text,
    reconcile_svar_owners,
    screen_identity_blockers,
)
from .svar_surface_distance import (
    ANCHOR_METHOD,
    DISTANCE_METHOD,
    POLYGON_TYPES,
    SurfaceScreen,
    prepare_surface_screen,
)

__all__ = [
    "SOUTHERN_SWEDEN_LAKE_REVIEW_TARGETS",
    "build_sweden_lake_candidate_registry",
    "write_sweden_lake_candidate_registry",
]

SOUTHERN_SWEDEN_LAKE_REVIEW_TARGETS = (
    "Bjäresjösjön",
    "Havgårdssjön",
    "Finjasjön",
    "Östra Ringsjön",
    "Gullåkra",
    "Vesums mossar",
)
_TARGET_REGISTRY_ALIASES = {"bjaresjosjon": ("bjaresjo",)}
_MAX_POLLEN_MATCH_DISTANCE_KM = 2.5
# One micrometre is a conservative computational tie margin, not site accuracy.
_DISTANCE_TIE_MARGIN_KM = 1e-9
_SAMPLING_MISSING_INPUTS = (
    "bathymetry and basin depth",
    "sediment preservation and prior coring history",
    "shore access and landowner contact",
    "permit requirements",
    "field hazards and logistics",
)


class _CandidateFeature(TypedDict):
    type: str
    geometry: dict[str, object]
    properties: dict[str, object]


class _PollenPoint(TypedDict):
    latitude: float
    longitude: float
    source_record: str


def build_sweden_lake_candidate_registry(
    *,
    svar_geojson_path: Path,
    pollen_geojson_paths: Sequence[Path],
    generated_on: str,
    named_targets: Sequence[str] = SOUTHERN_SWEDEN_LAKE_REVIEW_TARGETS,
) -> tuple[dict[str, object], dict[str, object]]:
    """Derive a compact official registry for evidence-linked and named lakes."""
    lake_rows, accounting = read_screened_registry(svar_geojson_path)
    excluded_coordinate_refusals: Counter[str] = Counter()
    blockers = screen_identity_blockers(
        svar_geojson_path, accounting, coordinate_refusals=excluded_coordinate_refusals
    )
    owners = tuple(
        SvarOwner(row["lake_id"], native_owner_text(row["properties"].get("sj_uuid")))
        for row in lake_rows
    )
    postures = reconcile_svar_owners(owners)
    owner_counts = dict(sorted(Counter(postures).items()))
    coordinate_reasons = [
        geometry_coordinate_refusal(row["feature"].get("geometry")) for row in lake_rows
    ]
    blocker_reasons = [
        geometry_coordinate_refusal(row["feature"].get("geometry")) for row in blockers
    ]
    lake_coordinate_refusals = Counter(
        reason for reason in (*coordinate_reasons, *blocker_reasons) if reason
    )
    lake_coordinate_refusals.update(excluded_coordinate_refusals)
    qualified_ids = {
        row["lake_id"]
        for row, posture, reason in zip(
            lake_rows, postures, coordinate_reasons, strict=True
        )
        if posture == "registry_id" and reason is None
    }
    pollen_points, pollen_coordinate_review = _load_pollen_points(pollen_geojson_paths)
    matchable = [
        row
        for row, reason in zip(lake_rows, coordinate_reasons, strict=True)
        if reason is None
    ]
    matchable.extend(
        row
        for row, reason in zip(blockers, blocker_reasons, strict=True)
        if reason is None
    )
    surface_screen = (
        prepare_surface_screen(matchable)
        if any(row["source_geometry_type"] in POLYGON_TYPES for row in matchable)
        else None
    )
    locations = (
        surface_screen.locations
        if surface_screen is not None
        else {id(row): (row["longitude"], row["latitude"]) for row in lake_rows}
    )
    location_conflicts = count_conflicting_locations(
        [
            (row["lake_id"], locations[id(row)][1], locations[id(row)][0])
            for row in lake_rows
            if id(row) in locations
        ]
    )
    geometry_refusals: Counter[str] = Counter()
    if lake_coordinate_refusals:
        pollen_matches: dict[str, list[tuple[float, str]]] = {}
        unresolved_points = [point["source_record"] for point in pollen_points]
    else:
        pollen_matches, unresolved_points = _match_pollen_points(
            matchable,
            pollen_points,
            qualified_ids,
            surface_screen=surface_screen,
            geometry_refusals=geometry_refusals,
        )
    all_target_matches, unresolved_targets = _match_named_targets(
        [*lake_rows, *blockers], named_targets
    )
    if surface_screen is not None:
        qualified_ids.difference_update(
            row["lake_id"] for row in lake_rows if id(row) not in locations
        )
    target_matches = {
        name: identity
        for name, identity in all_target_matches.items()
        if identity in qualified_ids
    }
    unresolved_targets = (
        *unresolved_targets,
        *(
            name
            for name, identity in all_target_matches.items()
            if identity not in qualified_ids
        ),
    )
    source_name_keys = {row["name_key"] for row in [*lake_rows, *blockers]}
    lake_rows = [
        row
        for row, posture, reason in zip(
            lake_rows, postures, coordinate_reasons, strict=True
        )
        if posture == "registry_id" and reason is None
    ]

    selection_reasons: dict[str, set[str]] = defaultdict(set)
    for lake_id in pollen_matches:
        selection_reasons[lake_id].add("direct_pollen_proximity")
    for lake_id in target_matches.values():
        selection_reasons[lake_id].add("named_target_review")

    zero_float_ids = {
        row["lake_id"]
        for row in lake_rows
        if row["lake_id"] in selection_reasons
        and isinstance(row["properties"].get("area_km2"), float)
        and row["properties"]["area_km2"] == 0.0
        and row["properties"].get("area_unit") == "km2"
    }
    areas = (
        read_svar_area_literals(
            svar_geojson_path,
            expected_sha256=str(accounting["registry_sha256"]),
            selected_ids=zero_float_ids,
        )
        if zero_float_ids
        else {}
    )
    features: list[_CandidateFeature] = []
    for row in lake_rows:
        lake_id = row["lake_id"]
        if lake_id not in selection_reasons or id(row) not in locations:
            continue
        properties = dict(row["properties"])
        pollen_evidence = sorted(pollen_matches.get(lake_id, ()))
        raw_area, source_unit = areas.get(
            lake_id, (properties.get("area_km2"), properties.get("area_unit"))
        )
        area, area_status = qualify_svar_area(raw_area, source_unit)
        sampling_screen = _sampling_area_screen(
            lake_name=str(properties.get("name", "")), area_km2=area
        )
        if isinstance(raw_area, SourceFloat):
            properties["source_area_literal"] = raw_area.source_token
        elif not isinstance(raw_area, float):
            properties["source_area_literal"] = raw_area
        else:
            properties["source_area_decoded_value"] = raw_area
        properties["area_km2"] = area
        properties["area_admission_status"] = area_status
        properties.update(
            {
                "candidate_selection_reasons": sorted(selection_reasons[lake_id]),
                "matched_pollen_records": [record for _, record in pollen_evidence],
                "nearest_pollen_distance_km": (
                    round(min(distance for distance, _ in pollen_evidence), 4)
                    if pollen_evidence
                    else None
                ),
                "pollen_match_distance_method": (
                    DISTANCE_METHOD
                    if row["source_geometry_type"] in POLYGON_TYPES
                    else "source_point_haversine"
                )
                if pollen_evidence
                else None,
                "source_geometry_type": row["source_geometry_type"],
                "representative_point_method": (
                    ANCHOR_METHOD
                    if row["source_geometry_type"] in POLYGON_TYPES
                    else "official_geometry_representative_point"
                ),
                "sampling_area_screen": sampling_screen,
                "sampling_readiness_posture": "site_review_required",
                "sampling_known_inputs": [
                    "official lake identity",
                    "official geometry-derived location",
                    "mapped water-surface area",
                ],
                "sampling_missing_inputs": list(_SAMPLING_MISSING_INPUTS),
                "temporal_posture": "current_hydrographic_identity_only",
            }
        )
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": list(locations[id(row)]),
                },
                "properties": properties,
            }
        )

    features.sort(
        key=lambda feature: (
            normalize_name(str(feature["properties"].get("name", ""))),
            str(feature["properties"].get("sjoid", "")),
        )
    )
    target_rows = [
        {
            "requested_name": target,
            "registry_match": target_matches.get(target, ""),
            "registry_status": (
                "matched"
                if target in target_matches
                else "unresolved_identity"
                if any(
                    key in source_name_keys
                    for key in (
                        normalize_name(target),
                        *_TARGET_REGISTRY_ALIASES.get(normalize_name(target), ()),
                    )
                )
                else "not_present_in_svar_lakes"
            ),
        }
        for target in named_targets
    ]
    registry: dict[str, object] = {
        "type": "FeatureCollection",
        "schema_version": "sweden-lake-candidate-registry.v1",
        "generated_on": generated_on,
        "source": "SMHI SVAR",
        "source_snapshot": svar_geojson_path.name,
        "selection": {
            "pollen_match_distance_km": _MAX_POLLEN_MATCH_DISTANCE_KM,
            "pollen_match_distance_method": (
                _pollen_distance_method(matchable, surface_screen)
            ),
            "rule": (
                "retain the nearest qualified official SVAR feature to each governed pollen point "
                "within 2.5 km, plus exact named-target registry matches; "
                "point and water-surface candidates with unlike metrics are not ranked against each other"
            ),
            "pollen_point_count": len(pollen_points),
            "candidate_count": len(features),
        },
        "features": features,
    }
    exclusions = accounting["screening_exclusions"]
    if not isinstance(exclusions, list):
        raise ValueError("SVAR screening exclusions are unavailable")
    accounting["screening_exclusions"] = [
        {"reason_code": item["reason_code"]} for item in exclusions
    ]
    review: dict[str, object] = {
        "schema_version": "sweden-lake-candidate-registry-review.v2",
        "generated_on": generated_on,
        "source": "SMHI SVAR",
        **accounting,
        "pollen_coordinate_review": pollen_coordinate_review,
        "owner_reconciliation": {
            "qualified_count": len(lake_rows),
            "owner_posture_counts": owner_counts,
            "source_coordinate_refusal_counts": dict(
                sorted(lake_coordinate_refusals.items())
            ),
            "source_geometry_refusal_counts": (
                dict(sorted(surface_screen.refusals.items()))
                if surface_screen is not None
                else {}
            ),
            "pollen_geometry_refusal_counts": dict(sorted(geometry_refusals.items())),
            "conflicting_location_id_count": location_conflicts,
            "unresolved_pollen_count": len(unresolved_points),
        },
        "candidate_count": len(features),
        "pollen_linked_lake_count": len(pollen_matches),
        "named_target_match_count": len(target_matches),
        "unresolved_named_target_count": len(unresolved_targets),
        "named_targets": target_rows,
        "sampling_readiness_rule": (
            "registry identity, representative location, and mapped area complete an "
            "area screen only; every retained lake still requires bathymetry, sediment, "
            "access, permit, hazard, and logistics review"
        ),
        "temporal_rule": (
            "SVAR represents current hydrographic identity. Dated evidence remains on "
            "the linked pollen, archaeology, and ancient-DNA records."
        ),
    }
    return registry, review


def write_sweden_lake_candidate_registry(
    *,
    registry_path: Path,
    review_path: Path,
    registry: dict[str, object],
    review: dict[str, object],
) -> None:
    """Write the compact registry and its governed selection review."""
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")


def _load_pollen_points(
    paths: Sequence[Path],
) -> tuple[list[_PollenPoint], dict[str, object]]:
    """Refuse invalid source coordinates without coercion or implicit wrapping."""
    points: list[_PollenPoint] = []
    refusals: Counter[str] = Counter()
    inventory: Counter[str] = Counter()
    sources = []
    for path in paths:
        source_bytes = path.read_bytes()
        payload = json.loads(source_bytes)
        features = payload.get("features", [])
        if not isinstance(features, list):
            raise ValueError(f"{path} does not contain a GeoJSON feature list")
        sources.append({"sha256": hashlib.sha256(source_bytes).hexdigest()})
        for feature in features:
            disposition = source_country_disposition(feature, "Sweden")
            if disposition is not None:
                inventory[disposition] += 1
                continue
            assert isinstance(feature, dict)
            properties = feature["properties"]
            assert isinstance(properties, dict)
            geometry = feature.get("geometry")
            point, reason = qualify_point_geometry(geometry)
            if point is None:
                assert reason is not None
                refusals[reason] += 1
                continue
            longitude, latitude = point
            points.append(
                {
                    "latitude": float(latitude),
                    "longitude": float(longitude),
                    "source_record": f"{properties.get('layer_key', '')}:{properties.get('record_id', '')}",
                }
            )
    return points, {
        "sources": sources,
        "accepted_point_count": len(points),
        "refusal_counts": dict(sorted(refusals.items())),
        "source_inventory_counts": dict(sorted(inventory.items())),
        "longitude_policy": "source_wgs84_without_implicit_wrapping",
        "literal_custody": "unchanged_source_bytes_identified_by_sha256",
    }


def _match_pollen_points(
    lake_rows: Sequence[LakeRow],
    pollen_points: Sequence[_PollenPoint],
    qualified_ids: set[str],
    *,
    surface_screen: SurfaceScreen | None = None,
    geometry_refusals: Counter[str] | None = None,
) -> tuple[dict[str, list[tuple[float, str]]], list[str]]:
    matches: dict[str, list[tuple[float, str]]] = defaultdict(list)
    unresolved: list[str] = []
    if not lake_rows:
        return {}, unresolved
    point_rows = (
        [row for row in lake_rows if row["source_geometry_type"] == "Point"]
        if surface_screen is not None
        else lake_rows
    )
    for point in pollen_points:
        distances = [
            (
                haversine_km(
                    latitude_a=float(point["latitude"]),
                    longitude_a=float(point["longitude"]),
                    latitude_b=float(lake["latitude"]),
                    longitude_b=float(lake["longitude"]),
                ),
                lake,
            )
            for lake in point_rows
        ]
        if surface_screen is not None:
            surface_distances, refusal = surface_screen.nearby(
                point["longitude"],
                point["latitude"],
                _MAX_POLLEN_MATCH_DISTANCE_KM * 1000.0,
            )
            if surface_distances and any(
                distance <= _MAX_POLLEN_MATCH_DISTANCE_KM for distance, _ in distances
            ):
                refusal = "incomparable_point_and_surface_candidates"
            if refusal is not None:
                unresolved.append(point["source_record"])
                if geometry_refusals is not None:
                    geometry_refusals[refusal] += 1
                continue
            if surface_distances:
                distances = surface_distances
        if not distances:
            continue
        distance = min(distance for distance, _ in distances)
        nearest = [
            lake
            for value, lake in distances
            if math.isclose(
                value, distance, rel_tol=0.0, abs_tol=_DISTANCE_TIE_MARGIN_KM
            )
        ]
        if len(nearest) != 1 or nearest[0]["lake_id"] not in qualified_ids:
            if distance <= _MAX_POLLEN_MATCH_DISTANCE_KM:
                unresolved.append(point["source_record"])
            continue
        lake = nearest[0]
        if distance <= _MAX_POLLEN_MATCH_DISTANCE_KM:
            matches[str(lake["lake_id"])].append(
                (round(distance, 4), str(point["source_record"]))
            )
    return dict(matches), sorted(unresolved)


def _pollen_distance_method(
    rows: Sequence[LakeRow], surface_screen: SurfaceScreen | None
) -> str:
    if surface_screen is None:
        return "source_point_haversine"
    if any(row["source_geometry_type"] == "Point" for row in rows):
        return "separate_surface_grid_and_point_haversine"
    return DISTANCE_METHOD


def _match_named_targets(
    lake_rows: Sequence[LakeRow],
    named_targets: Sequence[str],
) -> tuple[dict[str, str], tuple[str, ...]]:
    by_name: dict[str, list[str]] = defaultdict(list)
    for lake in lake_rows:
        by_name[str(lake["name_key"])].append(str(lake["lake_id"]))
    matches: dict[str, str] = {}
    unresolved = []
    for target in named_targets:
        target_key = normalize_name(target)
        candidate_keys = (target_key, *_TARGET_REGISTRY_ALIASES.get(target_key, ()))
        lake_ids = [
            lake_id for key in candidate_keys for lake_id in by_name.get(key, ())
        ]
        if len(lake_ids) == 1:
            matches[target] = lake_ids[0]
        else:
            unresolved.append(target)
    return matches, tuple(unresolved)


def _sampling_area_screen(*, lake_name: str, area_km2: float | None) -> str:
    normalized_name = normalize_name(lake_name)
    if any(term in normalized_name for term in ("mosse", "myr", "karr")):
        return "wetland_identity_review"
    if area_km2 is None:
        return "mapped_area_unresolved"
    if area_km2 < 0.05:
        return "micro_basin_review"
    if area_km2 < 0.15:
        return "compact_lake_review"
    if area_km2 > 20:
        return "large_lake_site_selection_required"
    return "lake_area_screen_complete"
