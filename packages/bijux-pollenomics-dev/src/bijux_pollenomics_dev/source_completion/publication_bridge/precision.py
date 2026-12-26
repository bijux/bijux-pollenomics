"""Evaluate written coordinate precision without authenticating physical cores."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any

_DMS = re.compile(r"^(\d{1,3})\.(\d{2})\.(\d{2}(?:\.\d+)?)([NSEW])$")


def written_region(text: str | None, axis: str) -> tuple[Decimal, Decimal] | None:
    """Return the rounding region conditional on the literal DMS resolution.

    This represents written seconds, not geodetic accuracy, a survey method or
    an authenticated CRS. Decimal Excel display formats do not supply accuracy.
    """
    match = _DMS.fullmatch(text or "")
    if match is None:
        return None
    degrees, minutes, seconds, direction = match.groups()
    if direction not in ("NS" if axis == "latitude" else "EW"):
        return None
    degree, minute, second = Decimal(degrees), Decimal(minutes), Decimal(seconds)
    maximum = Decimal(90 if axis == "latitude" else 180)
    if minute >= 60 or second >= 60 or degree > maximum:
        return None
    value = degree + minute / 60 + second / 3600
    if value > maximum:
        return None
    if direction in "SW":
        value = -value
    unit = Decimal(1).scaleb(-len(seconds.partition(".")[2])) / 3600
    return max(-maximum, value - unit / 2), min(maximum, value + unit / 2)


def region_candidates(
    latitude: str | None,
    longitude: str | None,
    candidates: list[dict[str, Any]],
) -> dict[str, Any]:
    """Retain every publication-point candidate in a supported written region."""
    lat = written_region(latitude, "latitude")
    lon = written_region(longitude, "longitude")
    matches = []
    if lat is not None and lon is not None:
        for row in candidates:
            try:
                y, x = Decimal(row["latitude_raw"]), Decimal(row["longitude_raw"])
            except (InvalidOperation, TypeError, KeyError):
                continue
            if (
                y.is_finite()
                and x.is_finite()
                and lat[0] <= y <= lat[1]
                and lon[0] <= x <= lon[1]
            ):
                matches.append(row["source_id"])
    return {
        "latitude_dms_raw": latitude,
        "longitude_dms_raw": longitude,
        "latitude_written_region": None if lat is None else [str(v) for v in lat],
        "longitude_written_region": None if lon is None else [str(v) for v in lon],
        "coordinate_candidate_source_ids": sorted(matches),
        "candidate_population": "retained_Swedish_publication_point_claims",
        "physical_candidate_population_complete": False,
        "publication_coordinate_uncertainty": "not_authenticated",
        "outside_written_region_excludes_physical_identity": False,
        "precision_status": "literal_seconds_rounding_conditional"
        if lat and lon
        else "unsupported_rounding_region",
        "physical_identity_status": "unresolved_competing_candidates"
        if len(matches) > 1
        else "unresolved_additional_evidence_required",
        "crs_and_measurement_accuracy": "not_authenticated",
        "physical_core_equivalence_admitted": False,
    }
