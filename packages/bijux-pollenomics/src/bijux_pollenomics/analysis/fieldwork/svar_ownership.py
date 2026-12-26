"""Reconcile SVAR owner keys before matching or scoring source occurrences."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.spatial.representative_points import (
    geometry_to_representative_point,
)

from .candidate_accounting import LakeRow, _finite, _unique, normalize_name
from .source_qualification import geometry_coordinate_refusal


@dataclass(frozen=True)
class SvarOwner:
    """Source owner identifiers; empty values do not establish identity."""

    registry_id: str
    registry_uuid: str


def native_owner_text(value: object) -> str:
    """Keep valid text identities without coercing null or numeric literals."""
    return value.strip() if isinstance(value, str) else ""


def reconcile_svar_owners(owners: Sequence[SvarOwner]) -> tuple[str, ...]:
    """Return independent admission postures without assigning conflicting IDs."""
    ids = Counter(owner.registry_id for owner in owners if owner.registry_id)
    uuids = Counter(owner.registry_uuid for owner in owners if owner.registry_uuid)
    postures = []
    for owner in owners:
        if owner.registry_id and ids[owner.registry_id] > 1:
            postures.append("conflicting_registry_id")
        elif owner.registry_uuid and uuids[owner.registry_uuid] > 1:
            postures.append("conflicting_registry_uuid")
        elif owner.registry_id:
            postures.append("registry_id")
        elif owner.registry_uuid:
            postures.append("uuid_only")
        else:
            postures.append("identity_unresolved")
    return tuple(postures)


def count_conflicting_locations(
    owners: Sequence[tuple[str, float, float]],
) -> int:
    """Count native IDs with multiple source points without publishing keys."""
    locations: dict[str, set[tuple[float, float]]] = defaultdict(set)
    for identity, latitude, longitude in owners:
        if identity:
            locations[identity].add((latitude, longitude))
    return sum(len(points) > 1 for points in locations.values())


def screen_identity_blockers(
    path: Path,
    accounting: dict[str, object],
    *,
    coordinate_refusals: Counter[str] | None = None,
) -> list[LakeRow]:
    """Retain valid source points from excluded rows as non-admitting blockers.

    The historical screening owner is unchanged. A byte-bound second read
    retains spatial competition even when name or identity was unavailable.
    """
    exclusions = accounting["screening_exclusions"]
    if not isinstance(exclusions, list):
        raise ValueError("SVAR screening exclusions are unavailable")
    if not exclusions:
        return []
    source = path.read_bytes()
    if sha256(source).hexdigest() != accounting["registry_sha256"]:
        raise ValueError("SVAR registry changed during owner reconciliation")
    payload: Any = json.loads(
        source, object_pairs_hook=_unique, parse_float=_finite, parse_constant=_finite
    )
    blockers: list[LakeRow] = []
    for item in exclusions:
        feature = payload["features"][item["source_feature_index"]]
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        reason = geometry_coordinate_refusal(geometry)
        if reason:
            if coordinate_refusals is not None:
                coordinate_refusals[reason] += 1
            continue
        if not isinstance(feature, dict) or not isinstance(geometry, dict):
            continue
        raw_properties = feature.get("properties")
        properties = raw_properties if isinstance(raw_properties, dict) else {}
        try:
            point = geometry_to_representative_point(geometry)
        except (OverflowError, ValueError, TypeError):
            continue
        if point is None or not all(math.isfinite(value) for value in point[:2]):
            continue
        longitude, latitude, geometry_type = point
        name = properties.get("name")
        blockers.append(
            {
                "lake_id": "",
                "name_key": normalize_name(name) if isinstance(name, str) else "",
                "latitude": round(latitude, 6),
                "longitude": round(longitude, 6),
                "source_geometry_type": geometry_type,
                "feature": feature,
                "properties": properties,
            }
        )
    return blockers
