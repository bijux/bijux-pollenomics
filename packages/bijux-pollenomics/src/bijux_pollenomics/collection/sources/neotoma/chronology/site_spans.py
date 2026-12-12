from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import isfinite
from typing import Literal, TypedDict

from bijux_pollenomics.core.text import clean_optional_text


class AgeRangeAggregate(TypedDict):
    units: str
    ageold: float | None
    ageyoung: float | None


NeotomaAgeSystem = Literal[
    "calibrated_radiocarbon_bp",
    "calendar_bp",
    "uncalibrated_radiocarbon_bp",
    "varve_bp",
]

_AGE_SYSTEM_BY_NORMALIZED_UNITS: dict[str, NeotomaAgeSystem] = {
    "cal bp": "calendar_bp",
    "calendar years before present": "calendar_bp",
    "calendar years bp": "calendar_bp",
    "calibrated radiocarbon years bp": "calibrated_radiocarbon_bp",
    "calibrated years bp": "calibrated_radiocarbon_bp",
    "radiocarbon years bp": "uncalibrated_radiocarbon_bp",
    "uncalibrated radiocarbon years bp": "uncalibrated_radiocarbon_bp",
    "varve years bp": "varve_bp",
}
_COMPARABLE_AGE_SYSTEMS = frozenset({"calibrated_radiocarbon_bp", "calendar_bp"})
_AGE_SYSTEM_PRIORITY: dict[NeotomaAgeSystem, int] = {
    "calibrated_radiocarbon_bp": 0,
    "calendar_bp": 1,
    "uncalibrated_radiocarbon_bp": 2,
    "varve_bp": 3,
}


def merge_age_ranges(
    age_ranges_by_units: dict[str, AgeRangeAggregate],
    values: object,
) -> None:
    """Aggregate Neotoma age ranges by units."""
    if not isinstance(values, list):
        return
    for item in values:
        if not isinstance(item, dict):
            continue
        units = clean_optional_text(item.get("units") or item.get("agetype"))
        if not units:
            continue
        target = age_ranges_by_units.setdefault(
            units,
            {"units": units, "ageold": None, "ageyoung": None},
        )
        age_old = numeric_age_value(
            _first_populated_value(item, ("ageold", "ageolder", "older"))
        )
        age_young = numeric_age_value(
            _first_populated_value(item, ("ageyoung", "ageyounger", "younger"))
        )
        if age_old is not None and (
            target["ageold"] is None or age_old > target["ageold"]
        ):
            target["ageold"] = age_old
        if age_young is not None and (
            target["ageyoung"] is None or age_young < target["ageyoung"]
        ):
            target["ageyoung"] = age_young


def reconcile_site_age_ranges(
    stored: object, datasets: Sequence[Mapping[str, object]]
) -> tuple[list[dict[str, object]], list[tuple[str, str]]]:
    """Display retained same-unit child extrema and disclose conflicting summaries.

    A missing child endpoint is never filled from a different source. Stored-only
    summaries remain labeled as such; neither route establishes continuous time
    support or complete source capture. Inputs are not mutated.
    """
    child: dict[str, AgeRangeAggregate] = {}
    for dataset in datasets:
        merge_age_ranges(child, dataset.get("agerange"))
        samples = dataset.get("samples")
        if isinstance(samples, list):
            for sample in samples:
                if isinstance(sample, dict):
                    merge_age_ranges(child, sample.get("ages"))
    original = (
        [dict(value) for value in stored if isinstance(value, dict)]
        if isinstance(stored, list)
        else []
    )
    result: list[dict[str, object]] = []
    notes: list[tuple[str, str]] = []
    seen_units: set[str] = set()
    for summary in original:
        units = clean_optional_text(summary.get("units"))
        if units and units in seen_units:
            raise ValueError("Duplicate Neotoma site age-summary units")
        if units:
            seen_units.add(units)
        nested = child.pop(units, None) if units else None
        if nested is None or (nested["ageyoung"] is None and nested["ageold"] is None):
            result.append(summary)
            if units:
                notes.append(
                    (
                        units,
                        "Site summary only; retained child endpoints are unavailable.",
                    )
                )
            continue
        result.append(dict(nested))
        summary_endpoints = (
            numeric_age_value(summary.get("ageyoung")),
            numeric_age_value(summary.get("ageold")),
        )
        child_endpoints = (nested["ageyoung"], nested["ageold"])
        incomplete = any(value is None for value in child_endpoints)
        if summary_endpoints != child_endpoints:
            previous = format_neotoma_age_range(summary) or "unavailable"
            note = f"Retained child range; site summary differs ({previous}). Child capture may be incomplete."
            if incomplete:
                note += " A child endpoint is unavailable."
            notes.append((units, note))
        elif incomplete:
            notes.append((units, "A retained child endpoint is unavailable."))
    for units in sorted(child):
        result.append(dict(child[units]))
        if child[units]["ageyoung"] is None or child[units]["ageold"] is None:
            notes.append((units, "A retained child endpoint is unavailable."))
    return result, notes


def numeric_age_value(value: object) -> float | None:
    """Return a finite source age while preserving zero and negative BP values."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            numeric = float(value)
        except OverflowError as error:
            raise ValueError("Neotoma site age exceeds finite numeric range") from error
        return numeric if isfinite(numeric) else None
    text = clean_optional_text(value)
    if not text:
        return None
    try:
        numeric = float(text)
    except ValueError:
        return None
    return numeric if isfinite(numeric) else None


def format_neotoma_age_range(age_range: Mapping[str, object]) -> str:
    """Render one aggregated Neotoma age range for popup display."""
    younger = numeric_age_value(age_range.get("ageyoung"))
    older = numeric_age_value(age_range.get("ageold"))
    if younger is None and older is None:
        return ""
    if younger is None:
        return format_neotoma_age_value(older)
    if older is None:
        return format_neotoma_age_value(younger)
    return f"{format_neotoma_age_value(younger)} to {format_neotoma_age_value(older)}"


def format_neotoma_age_value(value: float | None) -> str:
    """Render a Neotoma numeric age without unnecessary decimal places."""
    if value is None:
        return ""
    rounded = round(value)
    if abs(value - rounded) < 1e-9:
        return str(int(rounded))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def neotoma_time_interval(
    age_ranges: Sequence[Mapping[str, object]],
) -> tuple[int, int] | None:
    """Refuse a compact interval for site-level age-range aggregates.

    Neotoma site ranges summarize extrema across datasets and samples. A single
    closed interval would fill every gap between those extrema and therefore
    claim continuous evidence that the source rows do not establish. Numeric
    chronology is published from sample-owned relational claims instead.
    """
    _ = age_ranges
    return None


def neotoma_time_label(
    age_ranges: Sequence[Mapping[str, object]],
    interval: tuple[int, int] | None,
) -> str:
    """Label site ranges as non-continuous context rather than one BP span."""
    _ = interval
    return "Source site age ranges (non-continuous context only)" if age_ranges else ""


def neotoma_age_range_units_supported(units: str) -> bool:
    """Return whether units can represent canonical calendar-BP site context."""
    return neotoma_age_range_system(units) in _COMPARABLE_AGE_SYSTEMS


def neotoma_age_range_system(units: str) -> NeotomaAgeSystem | None:
    """Classify an exact governed Neotoma age-unit label without inference."""
    normalized = " ".join(units.casefold().split())
    return _AGE_SYSTEM_BY_NORMALIZED_UNITS.get(normalized)


def neotoma_selected_age_system(
    age_ranges: Sequence[Mapping[str, object]],
) -> NeotomaAgeSystem | None:
    """Select one comparable system with a complete valid site interval."""
    candidates = {
        system
        for age_range in age_ranges
        if (
            system := neotoma_age_range_system(
                clean_optional_text(age_range.get("units"))
            )
        )
        in _COMPARABLE_AGE_SYSTEMS
        and _age_range_interval(age_range) is not None
    }
    if not candidates:
        return None
    return min(candidates, key=_AGE_SYSTEM_PRIORITY.__getitem__)


def neotoma_age_range_priority(age_range: Mapping[str, object]) -> tuple[int, str]:
    """Order governed age systems without treating them as interchangeable."""
    units = clean_optional_text(age_range.get("units"))
    normalized = units.casefold()
    system = neotoma_age_range_system(units)
    priority = (
        len(_AGE_SYSTEM_PRIORITY) if system is None else _AGE_SYSTEM_PRIORITY[system]
    )
    return (priority, normalized)


def round_age_value(value: object) -> int | None:
    """Round one Neotoma numeric age value to an integer BP year."""
    numeric = numeric_age_value(value)
    if numeric is None:
        return None
    return int(round(numeric))


def _age_range_interval(
    age_range: Mapping[str, object],
) -> tuple[int, int] | None:
    younger = round_age_value(age_range.get("ageyoung"))
    older = round_age_value(age_range.get("ageold"))
    if younger is None or older is None or younger > older:
        return None
    return (younger, older)


def _first_populated_value(
    item: Mapping[str, object], keys: Sequence[str]
) -> object | None:
    for key in keys:
        if key not in item:
            continue
        value = item[key]
        if value is not None and clean_optional_text(value):
            return value
    return None
