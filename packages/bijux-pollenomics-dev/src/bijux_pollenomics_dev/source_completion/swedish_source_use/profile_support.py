"""Bound observed-profile support without exposing raw coordinates or ages."""

from __future__ import annotations

from decimal import Decimal
import math
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_ownership.native_dataset import (
    native_dataset,
)

from .neotoma_json import decode_neotoma_source


def _finite_coordinate(value: object) -> bool:
    if type(value) is int:
        return True
    if type(value) is Decimal:
        return value.is_finite()
    return type(value) is float and math.isfinite(value)


def extend_sample_support(
    metadata: dict[str, Any], site: dict[str, Any]
) -> dict[str, Any]:
    """Retain all documented depth-unit aliases and the actual native order."""
    dataset = native_dataset(site)
    if not isinstance(dataset, dict):
        raise ValueError("Profile sample support has no native dataset")
    metadata["site_name"] = {
        "present": "sitename" in site,
        "value": site.get("sitename"),
    }
    for ordinal, sample in enumerate(dataset["samples"]):
        fields = metadata["samples"][str(sample["sampleid"])]
        for name in ("depthunit", "depth_unit", "depth_units"):
            fields[name] = {"present": name in sample, "value": sample.get(name)}
        fields["source_sample_ordinal"] = ordinal
    return metadata


def latitude_band(site: dict[str, Any]) -> dict[str, str]:
    """Assign only a wholly contained requested Swedish band in declared WGS84."""
    unavailable = {"band": "unresolved", "reason": "source_geography_unavailable"}
    source = site.get("geography")
    if source is None:
        return unavailable
    try:
        geo = decode_neotoma_source(source) if isinstance(source, str) else source
        if not isinstance(geo, dict):
            raise ValueError
        crs = geo.get("crs", {}).get("properties", {}).get("name")
        if crs not in {"EPSG:4326", "urn:ogc:def:crs:OGC:1.3:CRS84"}:
            return {"band": "unresolved", "reason": "source_coordinate_crs_unresolved"}
        points = (
            [geo["coordinates"]]
            if geo["type"] == "Point"
            else [point for ring in geo["coordinates"] for point in ring]
            if geo["type"] == "Polygon"
            else []
        )
        if not points or any(
            not isinstance(point, list)
            or len(point) != 2
            or any(not _finite_coordinate(value) for value in point)
            or not -180 <= point[0] <= 180
            or not -90 <= point[1] <= 90
            for point in points
        ):
            raise ValueError

        def band(latitude: int | float | Decimal) -> str:
            if latitude < 55:
                return "south of 55 degrees north"
            if latitude >= 67:
                return "at or north of 67 degrees north"
            lower = next(edge for edge in (55, 58, 61, 64) if latitude < edge + 3)
            return f"[{lower},{lower + 3}) degrees north"

        bands = {band(point[1]) for point in points}
        if len(bands) != 1:
            return {
                "band": "unresolved",
                "reason": "source_geometry_crosses_latitude_bands",
            }
        return {
            "band": next(iter(bands)),
            "reason": "whole_source_geometry",
        }
    except (ValueError, TypeError, KeyError, AttributeError):
        return {"band": "unresolved", "reason": "source_geography_invalid"}
