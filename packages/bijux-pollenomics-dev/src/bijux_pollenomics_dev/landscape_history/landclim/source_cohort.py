"""Derive the Swedish study roster from source records and boundary policy."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    LandClimPublishedEstimateRow,
)
from bijux_pollenomics.collection.spatial import classify_country, point_in_bbox
from bijux_pollenomics.config import NORDIC_BBOX


@dataclass(frozen=True, slots=True)
class SourceCohortDisposition:
    """One published row's conditional center-selection outcome."""

    grid_id: str
    window: str
    disposition: str
    country: str | None = None
    coordinate_refusal_reason: str | None = None


def derive_source_cohort(
    records: Sequence[LandClimPublishedEstimateRow],
    boundaries: Mapping[str, Mapping[str, object]],
) -> tuple[SourceCohortDisposition, ...]:
    """Account for all source rows under the declared bounding and center rules.

    Coordinate refusals cannot be assigned to a country. A selected center is a
    whole source cell, not a national-area intersection or ecological truth.
    """
    result = []
    seen = set()
    country_cache: dict[tuple[float, float], str] = {}
    for row in records:
        key = (row.cell_id, row.time_window)
        if key in seen:
            raise ValueError("duplicate published source cohort identity")
        seen.add(key)
        if row.longitude is None or row.latitude is None:
            result.append(
                SourceCohortDisposition(
                    row.cell_id,
                    row.time_window,
                    "coordinate_refused",
                    coordinate_refusal_reason=row.coordinate_refusal_reason,
                )
            )
            continue
        longitude, latitude = float(row.longitude), float(row.latitude)
        if not point_in_bbox(longitude, latitude, NORDIC_BBOX):
            reason, country = "outside_nordic_bbox", None
        elif not 55 <= latitude <= 70:
            reason, country = "outside_study_latitude", None
        else:
            coordinate = (longitude, latitude)
            if coordinate not in country_cache:
                country_cache[coordinate] = classify_country(
                    longitude, latitude, boundaries
                )
            country = country_cache[coordinate] or None
            reason = (
                "selected"
                if country == "Sweden"
                else "other_country"
                if country
                else "unassigned_or_boundary"
            )
        result.append(
            SourceCohortDisposition(row.cell_id, row.time_window, reason, country)
        )
    return tuple(result)
