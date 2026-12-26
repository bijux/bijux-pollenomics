"""Reconcile SVAR owner keys before matching or scoring source occurrences."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from .candidate_accounting import LakeRow, _finite, _screen, _unique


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


def screen_identity_blockers(
    path: Path, accounting: dict[str, object]
) -> list[LakeRow]:
    """Retain matchable points with unresolved identities as spatial blockers.

    This preserves the historical screening owner's output: a second byte-bound
    read examines only its identity exclusions and cannot promote an owner.
    """
    exclusions = accounting["screening_exclusions"]
    if not isinstance(exclusions, list):
        raise ValueError("SVAR screening exclusions are unavailable")
    identity_exclusions = [
        item for item in exclusions if str(item["reason_code"]).startswith("identity_")
    ]
    if not identity_exclusions:
        return []
    source = path.read_bytes()
    if sha256(source).hexdigest() != accounting["registry_sha256"]:
        raise ValueError("SVAR registry changed during owner reconciliation")
    payload: Any = json.loads(
        source, object_pairs_hook=_unique, parse_float=_finite, parse_constant=_finite
    )
    blockers = []
    for item in identity_exclusions:
        feature = payload["features"][item["source_feature_index"]]
        properties = feature["properties"]
        synthetic = {
            **feature,
            "properties": {**properties, "sjoid": "unresolved-owner"},
        }
        row, _ = _screen(synthetic)
        if row is None:
            continue
        row["lake_id"] = ""
        row["feature"] = feature
        row["properties"] = properties
        blockers.append(row)
        if "sj_uuid" in properties:
            item["source_fields"]["sj_uuid"] = properties["sj_uuid"]
    return blockers
