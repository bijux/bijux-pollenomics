"""Validate source-owned chronology depth and conflicting payload support."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
import math
from typing import Any

Row = Mapping[str, Any]
_OWNER_FIELDS = ("collection_unit_id", "site_id", "country_code")
_DEPTH_UNIT_FIELDS = ("depthunits", "depthunit", "depth_unit", "depth_units")
_CM = {"cm", "centimeter", "centimeters", "centimetre", "centimetres"}


def _number(value: object, name: str) -> tuple[int | float | None, str | None]:
    if value is None:
        return None, f"missing_{name}"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"invalid_{name}"
    try:
        if math.isfinite(value):
            return value, None
    except OverflowError:
        pass
    return None, f"nonfinite_{name}"


def _unit_contradiction(row: Row) -> bool:
    payload = row.get("source_payload")
    if not isinstance(payload, Mapping):
        return False
    return any(
        field in payload
        and payload[field] is not None
        and (
            not isinstance(payload[field], str)
            or payload[field].strip().casefold() not in _CM
        )
        for field in _DEPTH_UNIT_FIELDS
    )


def _owned(row: Row, owner: Row) -> bool:
    return all(
        isinstance(owner.get(field), str)
        and bool(owner[field])
        and row.get(field) == owner[field]
        for field in _OWNER_FIELDS
    )


def _control_support(
    controls: Sequence[Row], conflicts: Mapping[str, Row], owner: Row
) -> tuple[list[int | float], str, set[str]]:
    flags: set[str] = set()
    depths = []
    for control in controls:
        if not _owned(control, owner):
            flags.add("chronology_control_ownership_mismatch")
        if _unit_contradiction(control):
            flags.add("explicit_depth_unit_contradiction")
        point, reason = _number(
            control.get("source_payload", {}).get("depth"), "source_control_depth"
        )
        if reason:
            flags.add(reason)
        elif point is not None:
            depths.append(point)
        conflict = conflicts.get(control["chronology_control_id"])
        if conflict is None:
            continue
        detail = conflict.get("detail")
        variants = detail.get("variants") if isinstance(detail, Mapping) else None
        if (
            not isinstance(variants, list)
            or len(variants) < 2
            or not any(variant == control for variant in variants)
            or not any(variant != control for variant in variants)
        ):
            flags.add("conflicting_control_depth_support")
            continue
        for variant in variants:
            if (
                not isinstance(variant, Mapping)
                or not _owned(variant, owner)
                or variant.get("chronology_id") != control.get("chronology_id")
                or variant.get("chronology_control_id")
                != control["chronology_control_id"]
            ):
                flags.add("conflicting_control_depth_support")
                continue
            if _unit_contradiction(variant):
                flags.add("explicit_depth_unit_contradiction")
            alternate, alternate_reason = _number(
                variant.get("source_payload", {}).get("depth"), "source_control_depth"
            )
            if alternate_reason is not None or alternate != point:
                flags.add("conflicting_control_depth_support")
    if "conflicting_control_depth_support" in flags:
        status = "unavailable_conflicting_control_depth_support"
    elif flags:
        status = "unavailable_source_control_support"
    elif not depths:
        status = "unavailable_source_control_depths"
    else:
        status = "source_control_midpoint_envelope"
    return depths, status, flags


def _sample_depth_conflicted(sample: Row, conflict: Row | None) -> bool:
    """Compare only source fields that determine this sample's depth support."""
    if conflict is None:
        return False
    if not isinstance(sample.get("source_payload"), Mapping):
        return True
    detail = conflict.get("detail")
    variants = detail.get("variants") if isinstance(detail, Mapping) else None
    if not isinstance(variants, list) or len(variants) < 2:
        return True
    baseline = _number(sample.get("source_depth"), "source_depth")
    for variant in variants:
        if not isinstance(variant, Mapping) or not isinstance(
            variant.get("source_payload"), Mapping
        ):
            return True
        if variant.get("sample_id") != sample.get("sample_id") or any(
            variant.get(field) != sample.get(field)
            for field in ("dataset_id", *_OWNER_FIELDS)
        ):
            return True
        if _number(variant.get("source_depth"), "source_depth") != baseline:
            return True
        if _unit_contradiction(variant) != _unit_contradiction(sample):
            return True
    return False


def _sample_unit_contradicted(sample: Row, conflict: Row | None) -> bool:
    if _unit_contradiction(sample):
        return True
    detail = conflict.get("detail") if conflict is not None else None
    variants = detail.get("variants") if isinstance(detail, Mapping) else None
    return isinstance(variants, list) and any(
        isinstance(variant, Mapping)
        and variant.get("sample_id") == sample.get("sample_id")
        and all(
            variant.get(field) == sample.get(field)
            for field in ("dataset_id", *_OWNER_FIELDS)
        )
        and _unit_contradiction(variant)
        for variant in variants
    )


def _control_dispositions(
    controls: Sequence[Row], models: Mapping[str, Row], profiles: Sequence[Row]
) -> dict[str, dict[str, Any]]:
    """Account for each control without treating source support as admission."""
    dispositions: dict[str, dict[str, Any]] = {}
    profiles_by_model: dict[str, list[Row]] = defaultdict(list)
    for profile in profiles:
        model_id = profile.get("chronology_id")
        if isinstance(model_id, str):
            profiles_by_model[model_id].append(profile)
    for control in controls:
        control_id = control["chronology_control_id"]
        model_id = control.get("chronology_id")
        model = models.get(model_id) if isinstance(model_id, str) else None
        candidate_profiles = (
            profiles_by_model.get(model_id, []) if isinstance(model_id, str) else []
        )
        matches = [
            profile for profile in candidate_profiles if _owned(control, profile)
        ]
        if model is None:
            status = "chronology_model_unavailable"
        elif not _owned(control, model):
            status = "chronology_model_owner_mismatch"
        elif matches:
            status = "evaluated_in_profiles"
        else:
            status = "not_referenced_by_sample_profile"
        if status != "evaluated_in_profiles":
            matches = []
        dispositions[control_id] = {
            "chronology_id": model_id,
            "status": status,
            "profile_ids": sorted(profile["profile_id"] for profile in matches),
            "profile_envelope_statuses": {
                profile["profile_id"]: profile["control_envelope_status"]
                for profile in sorted(matches, key=lambda row: row["profile_id"])
            },
        }
    return dict(sorted(dispositions.items()))
