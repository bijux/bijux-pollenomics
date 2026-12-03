"""Selection indexes for point-layer atlas records."""

from collections.abc import Sequence
import math

from ....core.geospatial.geojson import JsonObject
from ..browser_coordinates import browser_coordinate_pair
from ..temporal_admission import (
    calendar_profile_metadata,
    feature_interval,
    feature_occurrence_intervals,
    feature_temporal_admission,
    finite_number,
)
from .search import SEARCH_ABI, SEARCH_KIND, build_search_index


def build_indexes(
    point_layers: Sequence[JsonObject],
    *,
    temporal_profile: str | None = None,
    include_search: bool = True,
) -> dict[str, object]:
    """Build deterministic country, spatial, temporal, and signal indexes."""
    profile_fields = calendar_profile_metadata(temporal_profile)
    countries: dict[str, dict[str, list[int]]] = {}
    spatial_cells: dict[str, dict[str, list[int]]] = {}
    time_intervals: list[list[object]] = []
    signals: dict[str, list[str]] = {}
    component_time_support = False
    for layer in point_layers:
        layer_key = str(layer.get("key", "")).strip()
        group = str(layer.get("group", "")).strip()
        species = str(layer.get("species_latin_name", "")).strip()
        for signal in (layer_key, group, species):
            if signal:
                signals.setdefault(signal, []).append(layer_key)
        raw_features = layer.get("features")
        if not isinstance(raw_features, list):
            continue
        for feature_index, feature in enumerate(raw_features):
            if not isinstance(feature, dict):
                continue
            country = str(feature.get("country", "")).strip() or "UNASSIGNED"
            countries.setdefault(country, {}).setdefault(layer_key, []).append(
                feature_index
            )
            coordinate_pair = browser_coordinate_pair(feature)
            if coordinate_pair is not None:
                latitude, longitude = coordinate_pair
                cell = f"{math.floor(latitude)}:{math.floor(longitude)}"
                spatial_cells.setdefault(cell, {}).setdefault(layer_key, []).append(
                    feature_index
                )
            component_time_support = component_time_support or (
                temporal_profile is None and "sample_chronologies" in feature
            )
            # Index the union for one feature, while retaining sample identities in nodes.
            components: list[tuple[float, float]] = []
            for start, end in sorted(
                feature_occurrence_intervals(feature, temporal_profile=temporal_profile)
            ):
                if components and start <= components[-1][1]:
                    components[-1] = (components[-1][0], max(end, components[-1][1]))
                else:
                    components.append((start, end))
            for interval in components:
                time_intervals.append(
                    [interval[0], interval[1], layer_key, feature_index]
                )
    return {
        "schema_version": "atlas-static-signed-indexes.v1"
        if temporal_profile is not None
        else "atlas-static-indexes.v2",
        **profile_fields,
        **({"component_time_support": True} if component_time_support else {}),
        **(
            {
                "search_index_abi": SEARCH_ABI,
                SEARCH_KIND: build_search_index(
                    point_layers, temporal_profile=temporal_profile
                ),
            }
            if include_search
            else {}
        ),
        "country_feature_indexes": _sorted_nested_indexes(countries),
        "spatial_degree_feature_indexes": _sorted_nested_indexes(spatial_cells),
        "time_interval_feature_indexes": sorted(
            time_intervals, key=lambda row: (row[0], row[1], row[2], row[3])
        ),
        "signal_layer_indexes": {
            key: sorted(set(value)) for key, value in sorted(signals.items())
        },
    }


def index_reference_count(payload: dict[str, object]) -> int:
    """Count point and detail references represented by an index payload."""
    country_rows = payload.get("country_feature_indexes")
    if not isinstance(country_rows, dict):
        return 0
    feature_reference_count = sum(
        len(indexes)
        for layers in country_rows.values()
        if isinstance(layers, dict)
        for indexes in layers.values()
        if isinstance(indexes, list)
    )
    detail_rows = payload.get("detail_record_asset_keys")
    detail_reference_count = len(detail_rows) if isinstance(detail_rows, dict) else 0
    return feature_reference_count + detail_reference_count


def _sorted_nested_indexes(
    rows: dict[str, dict[str, list[int]]],
) -> dict[str, dict[str, list[int]]]:
    return {
        outer_key: dict(sorted(inner_rows.items()))
        for outer_key, inner_rows in sorted(rows.items())
    }


__all__ = [
    "build_indexes",
    "feature_interval",
    "feature_temporal_admission",
    "finite_number",
    "index_reference_count",
]
