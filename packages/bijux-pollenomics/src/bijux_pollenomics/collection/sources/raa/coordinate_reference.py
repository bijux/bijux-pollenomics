"""CRS admission for the archived WFS degree-coordinate profile."""

from __future__ import annotations

from collections.abc import Mapping

_DEGREE_CRS_NAMES = frozenset({"EPSG:4326", "urn:ogc:def:crs:EPSG::4326"})


def validate_degree_crs(payload: Mapping[str, object]) -> None:
    """Refuse incompatible explicit claims; absent CRS remains unverified.

    GeoJSON coordinate owners can also declare a CRS on features and nested
    geometries. Properties are source attributes and do not own coordinates.
    """
    pending: list[Mapping[str, object]] = [payload]
    while pending:
        value = pending.pop()
        _validate_declaration(value)
        if value.get("type") == "FeatureCollection":
            children = value.get("features")
        elif value.get("type") == "GeometryCollection":
            children = value.get("geometries")
        elif value.get("type") == "Feature":
            geometry = value.get("geometry")
            children = [geometry] if isinstance(geometry, Mapping) else []
        else:
            children = []
        if isinstance(children, list):
            pending.extend(child for child in children if isinstance(child, Mapping))


def _validate_declaration(payload: Mapping[str, object]) -> None:
    crs = payload.get("crs")
    if crs is None:
        return
    if isinstance(crs, Mapping) and crs.get("type") == "name":
        properties = crs.get("properties")
        if isinstance(properties, Mapping):
            name = properties.get("name")
            if isinstance(name, str) and name in _DEGREE_CRS_NAMES:
                return
    raise ValueError(
        "RAÄ WFS page CRS is malformed or differs from requested EPSG:4326"
    )
