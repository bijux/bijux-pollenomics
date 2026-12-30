"""Source-coordinate aware candidate enumeration under WGS84."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from math import floor

from bijux_pollenomics.core.geospatial.distance import wgs84_inverse_geodesic

from .models import PhenomenonEvent


def _distance_within(
    source: PhenomenonEvent, target: PhenomenonEvent, radius: float
) -> bool:
    assert source.latitude is not None and source.longitude is not None
    assert target.latitude is not None and target.longitude is not None
    distance = wgs84_inverse_geodesic(
        latitude_a=source.latitude,
        longitude_a=source.longitude,
        latitude_b=target.latitude,
        longitude_b=target.longitude,
    )
    return distance.distance_km_unrounded <= radius


def _geodesic_exhaustive_pair_rows(
    events: tuple[PhenomenonEvent, ...], radius: float
) -> Iterable[tuple[PhenomenonEvent, PhenomenonEvent]]:
    located = tuple(event for event in events if event.has_valid_coordinates)
    for source in located:
        for target in located:
            if source.event_id != target.event_id and _distance_within(
                source, target, radius
            ):
                yield source, target


def _geodesic_indexed_pair_rows(
    events: tuple[PhenomenonEvent, ...], radius: float
) -> Iterable[tuple[PhenomenonEvent, PhenomenonEvent]]:
    located = tuple(event for event in events if event.has_valid_coordinates)
    # Extremely narrow bands are unstable under binary64 division; the exact
    # all-pairs path also handles zero-radius coincident longitude encodings.
    width = radius / 110.0
    if width < 1e-10:
        yield from _geodesic_exhaustive_pair_rows(located, radius)
        return
    bands: dict[int, list[PhenomenonEvent]] = defaultdict(list)
    for event in located:
        assert event.latitude is not None
        bands[floor((event.latitude + 90.0) / width)].append(event)
    for source in located:
        assert source.latitude is not None
        band = floor((source.latitude + 90.0) / width)
        # 110 km/degree is below the WGS84 minimum meridional scale; an extra
        # band protects the conservative latitude bound against rounding.
        for neighbor in range(band - 2, band + 3):
            for target in bands.get(neighbor, ()):
                if source.event_id != target.event_id and _distance_within(
                    source, target, radius
                ):
                    yield source, target
