"""Summarize spatial and temporal context for declared fieldwork targets."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from bijux_pollenomics.adna.domain.locality import locality_sample_intervals

from ....adna.domain.locality import mapping_sample_intervals
from .models import _Target as Target


def overlapping_geojson_context(
    *,
    target: Target,
    features: Iterable[Mapping[str, Any]],
    time_start_bp: int,
    time_end_bp: int,
    within_radius: Callable[..., bool],
    intervals_overlap: Callable[..., bool],
) -> dict[str, int]:
    """Count legacy source references, not independent physical localities."""
    records = []
    localities = set()
    for feature in features:
        geometry = feature.get("geometry", {})
        properties = feature.get("properties", {})
        coordinates = geometry.get("coordinates", [])
        if (
            geometry.get("type") != "Point"
            or not isinstance(coordinates, (list, tuple))
            or len(coordinates) < 2
        ):
            continue
        if not within_radius(target, latitude=coordinates[1], longitude=coordinates[0]):
            continue
        if not intervals_overlap(
            time_start_bp,
            time_end_bp,
            properties.get("time_start_bp"),
            properties.get("time_end_bp"),
        ):
            continue
        source_url = properties.get("source_url")
        if not isinstance(source_url, str) or not source_url.strip():
            raise ValueError("SEAD legacy source reference is unavailable")
        records.append(feature)
        localities.add(source_url)
    return {"record_count": len(records), "locality_count": len(localities)}


def overlapping_human_context(
    *,
    target: Target,
    localities: Iterable[Any],
    time_start_bp: int,
    time_end_bp: int,
    within_radius: Callable[..., bool],
    intervals_overlap: Callable[..., bool],
) -> dict[str, int]:
    """Count localities and samples with overlapping owned intervals."""
    matched_localities = 0
    matched_samples = 0
    for locality in localities:
        coordinates = locality.coordinates
        if not within_radius(
            target, latitude=coordinates.latitude, longitude=coordinates.longitude
        ):
            continue
        sample_ids = {
            sample_id
            for sample_id, interval in locality_sample_intervals(locality)
            if intervals_overlap(
                time_start_bp, time_end_bp, interval.younger_bp, interval.older_bp
            )
        }
        if sample_ids:
            matched_localities += 1
            matched_samples += len(sample_ids)
    return {"locality_count": matched_localities, "sample_count": matched_samples}


def overlapping_animal_context(
    *,
    target: Target,
    localities: Iterable[Mapping[str, Any]],
    time_start_bp: int,
    time_end_bp: int,
    within_radius: Callable[..., bool],
    intervals_overlap: Callable[..., bool],
) -> dict[str, int]:
    """Count animal localities and sample totals within the declared bounds."""
    matched_localities = 0
    matched_samples = 0
    for locality in localities:
        if not within_radius(
            target,
            latitude=locality.get("latitude"),
            longitude=locality.get("longitude"),
        ):
            continue
        sample_ids = {
            support.sample_id
            for support, interval in mapping_sample_intervals(locality)
            if intervals_overlap(
                time_start_bp, time_end_bp, interval.younger_bp, interval.older_bp
            )
        }
        if sample_ids:
            matched_localities += 1
            matched_samples += len(sample_ids)
    return {"locality_count": matched_localities, "sample_count": matched_samples}
