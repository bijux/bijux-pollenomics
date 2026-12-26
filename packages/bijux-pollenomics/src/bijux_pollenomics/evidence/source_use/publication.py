"""Render narrowly typed public status surfaces without restricted input fields."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import csv
from html import escape
import io
import json
import math
from typing import Any

from .decisions import DecisionRecord, DecisionVerifier
from .materialization import InternalResult, authorize_plan


def public_surfaces(
    result: InternalResult,
    records: Sequence[DecisionRecord],
    *,
    context: Mapping[str, str],
    output_data_class: str,
    verify: DecisionVerifier | None,
    coordinates: tuple[float, float] | None = None,
) -> dict[str, bytes]:
    """Produce allowlisted surfaces; restrictions intersect across all sources.

    A withheld output contains no source IDs, source payloads, private value or
    coordinates. An approved numeric result still needs separate map and
    coordinate decisions. These surfaces are a scoped status-card consumer, not
    a blanket guarantee for independently maintained exporters.
    """
    if output_data_class not in {"counts", "derived_cover"}:
        raise ValueError("A supported output data class is required")
    if not isinstance(result, InternalResult):
        raise ValueError("A guarded internal result is required")
    plan = result.plan
    snapshot_records = tuple(records)
    snapshot_context = dict(context)
    public = authorize_plan(
        plan,
        (output_data_class, "exports"),
        ("public",),
        snapshot_records,
        context=snapshot_context,
        verify=verify,
    )
    value: int | float | None = None
    if public:
        if type(result.value) not in (int, float) or not math.isfinite(result.value):
            raise ValueError("Public status card requires a finite numeric result")
        value = result.value
    map_allowed = public and authorize_plan(
        plan,
        ("maps",),
        ("public",),
        snapshot_records,
        context=snapshot_context,
        verify=verify,
    )
    coordinate_allowed = map_allowed and authorize_plan(
        plan,
        ("coordinates",),
        ("public", "coordinate"),
        snapshot_records,
        context=snapshot_context,
        verify=verify,
    )
    geometry: dict[str, Any] | None = None
    if coordinate_allowed and coordinates is not None:
        if (
            not isinstance(coordinates, tuple)
            or len(coordinates) != 2
            or any(
                type(v) not in (int, float) or not math.isfinite(v) for v in coordinates
            )
            or not (-180 <= coordinates[0] <= 180 and -90 <= coordinates[1] <= 90)
        ):
            raise ValueError("Public coordinates are invalid")
        geometry = {"type": "Point", "coordinates": list(coordinates)}
    status = "available" if public else "withheld"
    disclosure = (
        "A scoped numeric result is available."
        if public
        else "Source-use decision does not permit public release."
    )
    csv_output = io.StringIO(newline="")
    writer = csv.writer(csv_output, lineterminator="\n")
    writer.writerow(("status", "value"))
    writer.writerow((status, "" if value is None else value))
    label = status if value is None else f"{status}: {value}"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="360" height="80" role="img">'
        '<title>Source-use status</title><text x="12" y="35">'
        + escape(label)
        + "</text></svg>\n"
    ).encode()
    card = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Source-use status</title><h1>'
        + escape(status)
        + "</h1><p>"
        + escape(disclosure)
        + "</p></html>\n"
    ).encode()
    feature_collection = {
        "type": "FeatureCollection",
        "features": []
        if geometry is None
        else [
            {"type": "Feature", "geometry": geometry, "properties": {"status": status}}
        ],
    }
    payload = {"status": status, "value": value}
    return {
        "status.csv": csv_output.getvalue().encode(),
        "summary.svg": svg,
        "thumbnail.svg": svg,
        "card.html": card,
        "map.geojson": (
            json.dumps(feature_collection, sort_keys=True, allow_nan=False) + "\n"
        ).encode(),
        "embedded.json": (
            json.dumps(payload, sort_keys=True, allow_nan=False) + "\n"
        ).encode(),
        "archive-metadata.json": (
            json.dumps(
                {"status": status, "coordinate_release": geometry is not None},
                sort_keys=True,
            )
            + "\n"
        ).encode(),
        "release.txt": (disclosure + "\n").encode(),
    }
