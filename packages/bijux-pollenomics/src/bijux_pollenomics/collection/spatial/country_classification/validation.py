"""Coordinate refusal and source-country comparison rules."""

from __future__ import annotations

from collections.abc import Mapping
import math

from .model import RawCountryComparison


def coordinate_refusal_reason(longitude: float, latitude: float) -> str | None:
    """Return the refusal reason for an invalid geographic coordinate."""
    if (
        isinstance(longitude, bool)
        or isinstance(latitude, bool)
        or not isinstance(longitude, (int, float))
        or not isinstance(latitude, (int, float))
    ):
        return "non_numeric_coordinate"
    if (isinstance(longitude, float) and not math.isfinite(longitude)) or (
        isinstance(latitude, float) and not math.isfinite(latitude)
    ):
        return "non_finite_coordinate"
    if longitude < -180 or longitude > 180:
        return "longitude_out_of_range"
    if latitude < -90 or latitude > 90:
        return "latitude_out_of_range"
    return None


def optional_country(raw_country: str | None) -> str | None:
    """Return a stripped country label or none when it is absent or blank."""
    if raw_country is None:
        return None
    normalized = raw_country.strip()
    return normalized or None


def normalized_country_aliases(aliases: Mapping[str, str] | None) -> dict[str, str]:
    """Refuse conflicting country claims for the same normalized source label."""
    result: dict[str, str] = {}
    for alias, country in (aliases or {}).items():
        key, target = alias.strip().casefold(), country.strip()
        if not key or not target:
            continue
        previous = result.get(key)
        if previous is not None and previous.casefold() != target.casefold():
            raise ValueError(f"Conflicting country alias: {key}")
        result[key] = target
    return result


def compare_raw_country(
    *,
    raw_country: str | None,
    derived_country: str,
    raw_country_aliases: Mapping[str, str] | None,
) -> RawCountryComparison:
    """Compare source country evidence with the derived canonical country."""
    aliases = normalized_country_aliases(raw_country_aliases)
    if raw_country is None:
        return "not_supplied"
    canonical_raw_country = raw_country
    if aliases:
        canonical_raw_country = aliases.get(raw_country.casefold(), raw_country)
    if canonical_raw_country.casefold() == derived_country.casefold():
        return "agrees"
    return "conflicts"
