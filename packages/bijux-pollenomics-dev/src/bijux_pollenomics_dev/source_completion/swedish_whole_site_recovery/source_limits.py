"""Qualify a privately reviewed source-model extent without selecting it."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from typing import Any


def _model(
    chronology: Mapping[str, Any], scope: Mapping[str, Any]
) -> dict[str, Any] | None:
    if chronology.get("status") != "permitted":
        return None
    field = chronology.get("chronologies")
    if (
        not isinstance(field, dict)
        or field.get("present") is not True
        or not isinstance(field.get("value"), list)
    ):
        return None
    matching = []
    for row in field["value"]:
        wrapped = row.get("chronology") if isinstance(row, dict) else None
        if (
            isinstance(wrapped, dict)
            and wrapped.get("chronologyid") == scope["chronology_id"]
        ):
            matching.append(wrapped)
    if len(matching) != 1:
        return None
    model = matching[0].get("chronology")
    note = model.get("notes") if isinstance(model, dict) else None
    if (
        not isinstance(note, str)
        or sha256(note.encode("utf-8")).hexdigest() != scope["note_sha256"]
    ):
        return None
    return matching[0]


def reviewed_depth_scope(
    chronology: Mapping[str, Any],
    support: Mapping[str, Any],
    scope: Mapping[str, Any] | None,
) -> str:
    """Compare authorized depth to privately reviewed bounds after source binding."""
    if scope is None:
        return "not_applicable"
    if _model(chronology, scope) is None:
        return "source_note_unavailable_or_changed"
    if (
        support.get("depth_status") != "documented_provider_cm_midpoint"
        or support.get("depth_unit") != scope["unit"]
    ):
        return "authorized_cm_depth_unavailable"
    value = support.get("depth")
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return "authorized_cm_depth_unavailable"
    try:
        depth = Decimal(str(value))
    except InvalidOperation:
        return "authorized_cm_depth_unavailable"
    if not depth.is_finite():
        return "authorized_cm_depth_unavailable"
    return (
        "inside_reviewed_source_range"
        if Decimal(scope["minimum"]) <= depth <= Decimal(scope["maximum"])
        else "outside_reviewed_source_range"
    )


def nonunique_reported_control_depths(
    chronology: Mapping[str, Any], scope: Mapping[str, Any] | None
) -> list[dict[str, Any]]:
    """Retain distinct source controls with equal reported depths as unresolved."""
    model = _model(chronology, scope) if scope is not None else None
    controls = model.get("chroncontrols") if model is not None else None
    if not isinstance(controls, list):
        return []
    by_depth: dict[Decimal, list[dict[str, Any]]] = defaultdict(list)
    seen: set[int] = set()
    for row in controls:
        if not isinstance(row, dict):
            raise ValueError("Source chronology control is malformed")
        identity = row.get("chroncontrolid")
        if type(identity) is not int or identity <= 0 or identity in seen:
            raise ValueError(
                "Source chronology control identity is missing or repeated"
            )
        seen.add(identity)
        if isinstance(row.get("depth"), bool):
            continue
        try:
            depth = Decimal(str(row.get("depth")))
        except InvalidOperation:
            continue
        if depth.is_finite():
            by_depth[depth].append(row)
    return [
        {
            "reported_depth_cm": str(depth),
            "source_controls": rows,
            "interpretation": "same_reported_depth_precision_and_linkage_unresolved",
        }
        for depth, rows in sorted(by_depth.items())
        if len(rows) > 1
    ]
