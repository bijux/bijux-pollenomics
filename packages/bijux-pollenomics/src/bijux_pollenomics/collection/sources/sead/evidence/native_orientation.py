"""Produce a source-bound, opt-in view of native SEAD endpoint directions."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from typing import Any, cast

from .normalization.chronology_policy import native_interval_orientation


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate SEAD chronology JSON key")
        result[key] = value
    return result


def _nonfinite(_value: str) -> object:
    raise ValueError("SEAD chronology JSON contains a nonfinite value")


def _retained(source: bytes, expected_sha256: str) -> dict[str, Any]:
    if (
        type(source) is not bytes
        or type(expected_sha256) is not str
        or len(expected_sha256) != 64
        or any(char not in "0123456789abcdef" for char in expected_sha256)
        or hashlib.sha256(source).hexdigest() != expected_sha256
    ):
        raise ValueError(
            "SEAD retained chronology bytes differ from the expected digest"
        )
    try:
        bundle = json.loads(
            source, object_pairs_hook=_unique, parse_constant=_nonfinite
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("SEAD retained chronology JSON is invalid") from error
    if (
        not isinstance(bundle, dict)
        or not isinstance(bundle.get("schema_version"), str)
        or bundle.get("schema_version")
        not in {
            "sead-chronology-claim-bundle.v1",
            "sead-chronology-claim-bundle.v2",
            "sead-chronology-claim-bundle.v3",
        }
    ):
        raise ValueError("SEAD retained chronology bundle version is unsupported")
    rows = bundle.get("claims")
    if (
        not isinstance(rows, list)
        or type(bundle.get("claim_count")) is not int
        or len(rows) != bundle["claim_count"]
    ):
        raise ValueError("SEAD retained chronology claim count differs")
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("SEAD retained chronology claim is invalid")
        identity = row.get("chronology_claim_id")
        if not isinstance(identity, str) or not identity or identity in seen:
            raise ValueError("SEAD retained chronology claim identity is invalid")
        seen.add(identity)
        if (
            row.get("source_family") != "sead"
            or not isinstance(row.get("claim_type"), str)
            or row.get("claim_type")
            not in {
                "dating_range",
                "relative_period",
                "analysis_entity_age",
                "geochronology",
                "dendrochronology",
            }
            or row.get("schema_version")
            != bundle["schema_version"].replace("-bundle.", ".")
            or not isinstance(row.get("source_age_value"), dict)
            or not isinstance(row.get("original_interval_orientation"), str)
            or row.get("original_interval_orientation")
            not in {"unavailable", "point", "younger_to_older", "older_to_younger"}
        ):
            raise ValueError(
                "SEAD retained chronology source or orientation is invalid"
            )
    return bundle


def build_native_orientation_overlay(
    source: bytes, *, expected_sha256: str
) -> dict[str, object]:
    """Recompute native directions from exact retained rows, without publication."""
    bundle = _retained(source, expected_sha256)
    changes = []
    for claim in bundle["claims"]:
        revised = native_interval_orientation(
            claim["claim_type"], claim["source_age_value"]
        )
        previous = claim["original_interval_orientation"]
        if revised != previous:
            changes.append(
                {
                    "chronology_claim_id": claim["chronology_claim_id"],
                    "previous": previous,
                    "native": revised,
                }
            )
    changes.sort(key=lambda row: row["chronology_claim_id"])
    return {
        "schema_version": "sead-native-orientation-overlay.v1",
        "orientation_policy": "native-orientation-v4",
        "source_bundle_sha256": expected_sha256,
        "source_bundle_schema": bundle["schema_version"],
        "claim_count": len(bundle["claims"]),
        "changes": changes,
    }


def apply_native_orientation_overlay(
    source: bytes, overlay: dict[str, object], *, expected_sha256: str
) -> dict[str, object]:
    """Recheck every overlay change and return a separately versioned view."""
    expected = build_native_orientation_overlay(source, expected_sha256=expected_sha256)
    try:
        supplied = json.dumps(
            overlay, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        canonical = json.dumps(
            expected, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError) as error:
        raise ValueError("SEAD native orientation overlay is invalid") from error
    if supplied != canonical:
        raise ValueError("SEAD native orientation overlay differs from its source")
    bundle = _retained(source, expected_sha256)
    rows = deepcopy(bundle["claims"])
    changes = {
        row["chronology_claim_id"]: row["native"]
        for row in cast(list[dict[str, str]], expected["changes"])
    }
    for claim in rows:
        if claim["chronology_claim_id"] in changes:
            claim["original_interval_orientation"] = changes[
                claim["chronology_claim_id"]
            ]
    return {
        "schema_version": "sead-native-orientation-view.v1",
        "orientation_policy": "native-orientation-v4",
        "scope": "orientation_only",
        "chronology_admission_revalidated": False,
        "source_bundle_sha256": expected_sha256,
        "source_bundle_schema": bundle["schema_version"],
        "claim_count": len(rows),
        "claims": rows,
    }
