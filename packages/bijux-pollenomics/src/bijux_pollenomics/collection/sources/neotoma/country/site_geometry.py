from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
import json
from math import isfinite

from bijux_pollenomics.collection.spatial import (
    classify_country,
    geometry_to_representative_point,
    point_in_bbox,
)
from bijux_pollenomics.core.geospatial.geojson import (
    Polygon,
    parse_multipolygon,
    parse_polygon,
    parse_position,
)
from bijux_pollenomics.core.text import clean_optional_text

from ..client import decode_neotoma_json_object


def classify_neotoma_site_country(
    site: dict[str, object],
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
) -> str:
    """Resolve a Neotoma site payload to one tracked Nordic country, if any."""
    representative_point = neotoma_site_representative_point(site)
    if representative_point is None:
        return ""
    longitude, latitude, _ = representative_point
    if not point_in_bbox(longitude=longitude, latitude=latitude, bbox=bbox):
        return ""
    return classify_country(longitude, latitude, country_boundaries)


def neotoma_site_representative_point(
    site: Mapping[str, object],
) -> tuple[float, float, str] | None:
    """Return one representative point for a Neotoma site payload."""
    geography_text = clean_optional_text(site.get("geography"))
    if not geography_text:
        return None
    try:
        geography = decode_neotoma_json_object(geography_text)
    except ValueError:
        return None
    # Refuse malformed structures before the generic subset fallback. Ring
    # shape checks do not establish polygon topology or geographic accuracy.
    geometry_type = str(geography.get("type", "")).strip()
    coordinates = geography.get("coordinates")
    if not _complete_coordinate_tree(coordinates):
        return None
    try:
        exact_coordinates = json.loads(geography_text, parse_float=_SourceDecimalToken)[
            "coordinates"
        ]
        if not _source_geographic_bounds(exact_coordinates):
            return None
    except (ValueError, InvalidOperation, RecursionError, KeyError, TypeError):
        return None
    if geometry_type == "Point" and parse_position(coordinates) is None:
        return None
    if geometry_type == "Polygon" and (
        not _usable_polygon(parse_polygon(coordinates))
        or not _source_rings_closed(exact_coordinates)
    ):
        return None
    if geometry_type == "MultiPolygon":
        polygons = parse_multipolygon(coordinates)
        if (
            not polygons
            or not all(_usable_polygon(polygon) for polygon in polygons)
            or not isinstance(exact_coordinates, list)
            or not all(_source_rings_closed(polygon) for polygon in exact_coordinates)
        ):
            return None
    return geometry_to_representative_point(geography)


class _SourceDecimalToken(str):
    """Retain a JSON decimal token until its coordinate role is known."""


def _bounded_decimal(text: str) -> Decimal:
    """Keep exact JSON decimal values without expanding unbounded exponents."""
    exponent = text.lower().partition("e")[2].lstrip("+-").lstrip("0")
    if len(exponent) > 5 or (exponent and int(exponent) > 10000):
        raise ValueError("Neotoma geometry exponent exceeds supported range")
    return Decimal(text)


def _source_geographic_bounds(value: object) -> bool:
    """Check native XY bounds before binary64 can round a vertex onto a pole."""
    if not isinstance(value, list) or not value:
        return False
    if isinstance(value[0], (int, _SourceDecimalToken)) and not isinstance(
        value[0], bool
    ):
        if (
            len(value) < 2
            or isinstance(value[1], bool)
            or not isinstance(value[1], (int, _SourceDecimalToken))
        ):
            return False

        def coordinate_decimal(coordinate: int | _SourceDecimalToken) -> Decimal:
            text = str(coordinate)
            mantissa = text.lower().partition("e")[0]
            if Decimal(mantissa).is_zero():
                return Decimal(0)
            return _bounded_decimal(text)

        longitude, latitude = (
            coordinate_decimal(coordinate) for coordinate in value[:2]
        )
        return -180 <= longitude <= 180 and -90 <= latitude <= 90
    return all(_source_geographic_bounds(child) for child in value)


def _usable_polygon(polygon: Polygon | None) -> bool:
    if not polygon:
        return False
    return all(len(ring) >= 4 and ring[0] == ring[-1] for ring in polygon)


def _source_rings_closed(value: object) -> bool:
    """Require closure across every source ordinate, before XY projection."""
    if not isinstance(value, list) or not value:
        return False
    try:
        for ring in value:
            if not isinstance(ring, list) or len(ring) < 4:
                return False
            positions = [
                [
                    _bounded_decimal(ordinate)
                    if isinstance(ordinate, _SourceDecimalToken)
                    else ordinate
                    for ordinate in position
                ]
                for position in ring
            ]
            if positions[0] != positions[-1]:
                return False
    except (ValueError, InvalidOperation, TypeError):
        return False
    return True


def _complete_coordinate_tree(value: object) -> bool:
    """Prevent a fallback point from omitting malformed coordinate branches."""
    if not isinstance(value, list) or not value:
        return False
    position = parse_position(value)
    if position is not None:
        longitude, latitude = position
        if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
            return False
        for coordinate in value[2:]:
            if isinstance(coordinate, bool) or not isinstance(coordinate, (int, float)):
                return False
            try:
                if not isfinite(coordinate):
                    return False
            except OverflowError:
                return False
        return True
    return all(_complete_coordinate_tree(child) for child in value)
