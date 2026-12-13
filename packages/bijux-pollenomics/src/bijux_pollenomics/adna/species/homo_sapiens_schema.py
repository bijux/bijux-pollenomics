from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation
import math
import re

from ...core.bp_time import (
    build_bp_interval_label,
    derive_bp_interval_from_mean_and_stddev,
    midpoint_bp_year,
)

__all__ = [
    "find_column",
    "find_optional_column",
    "resolve_homo_sapiens_schema",
    "sample_time_interval",
    "sample_time_label",
    "sample_time_input_reason",
    "sample_time_uncertainty_reason",
    "sample_time_mean",
    "schema_value",
]


def resolve_homo_sapiens_schema(fieldnames: Sequence[str]) -> dict[str, str | None]:
    """Map expected AADR metadata fields to raw anno column names."""
    return {
        "genetic_id": find_column(fieldnames, "Genetic ID"),
        "master_id": find_column(fieldnames, "Master ID", "Persistent Genetic ID"),
        "group_id": find_column(fieldnames, "Group ID"),
        "locality": find_column(fieldnames, "Locality"),
        "political_entity": find_column(fieldnames, "Political Entity"),
        "latitude": find_column(fieldnames, "Lat.", "Latitude"),
        "longitude": find_column(fieldnames, "Long.", "Longitude"),
        "publication": find_column(fieldnames, "Publication abbreviation"),
        "year_first_published": find_optional_column(
            fieldnames,
            "Year data from this individual was first published",
            "Year first published",
        ),
        "full_date": find_column(fieldnames, "Full Date"),
        "date_method": find_optional_column(fieldnames, "Method for Determining Date"),
        "date_mean_bp": find_column(fieldnames, "Date mean in BP"),
        "date_stddev_bp": find_optional_column(
            fieldnames, "Date standard deviation in BP"
        ),
        "data_type": find_column(fieldnames, "Data type"),
        "molecular_sex": find_column(fieldnames, "Molecular Sex"),
    }


def column_index(fieldnames: Sequence[str], *prefixes: str) -> int | None:
    """Resolve one selected field by ordinal, refusing competing source headings."""
    keys = tuple(prefix.casefold() for prefix in prefixes)
    matches = [
        index
        for index, field in enumerate(fieldnames)
        if any(field.casefold().startswith(key) for key in keys)
    ]
    if len(matches) > 1:
        raise ValueError(f"AADR source columns are ambiguous for {prefixes!r}")
    return matches[0] if matches else None


def find_column(fieldnames: Sequence[str], *prefixes: str) -> str:
    """Find one unambiguous column by exact name or stable prefix."""
    index = column_index(fieldnames, *prefixes)
    if index is not None:
        return fieldnames[index]
    raise ValueError(f"Could not find any of {prefixes!r} in anno columns")


def find_optional_column(fieldnames: Sequence[str], *prefixes: str) -> str | None:
    """Find a column by exact name or prefix when present."""
    index = column_index(fieldnames, *prefixes)
    return fieldnames[index] if index is not None else None


def sample_time_interval(
    row: Mapping[str, str], schema: Mapping[str, str | None]
) -> tuple[int, int] | None:
    """Derive one AADR BP interval from mean and standard deviation columns."""
    if sample_time_input_reason(row, schema):
        return None
    return derive_bp_interval_from_mean_and_stddev(
        schema_value(row, schema, "date_mean_bp"),
        schema_value(row, schema, "date_stddev_bp"),
    )


def sample_time_uncertainty_reason(
    row: Mapping[str, str], schema: Mapping[str, str | None]
) -> str:
    """Hold explicitly invalid deviations without interpreting them as zero."""
    raw = (schema_value(row, schema, "date_stddev_bp") or "").strip()
    if not raw or raw == "..":
        return ""
    if not _valid_source_number_spelling(raw):
        return "invalid_standard_deviation"
    try:
        value = Decimal(raw.replace(",", ""))
        converted = float(raw.replace(",", ""))
        if (
            not value.is_finite()
            or value < 0
            or (value > 0 and converted == 0)
            or not math.isfinite(converted * 2)
        ):
            return "invalid_standard_deviation"
    except (InvalidOperation, OverflowError, ValueError):
        return "invalid_standard_deviation"
    return ""


def sample_time_input_reason(
    row: Mapping[str, str], schema: Mapping[str, str | None]
) -> str:
    """Hold nonrepresentable input without changing legacy ordinary rounding."""
    reason = sample_time_uncertainty_reason(row, schema)
    if reason:
        return reason
    raw = (schema_value(row, schema, "date_mean_bp") or "").strip()
    if not raw or raw == "..":
        return ""
    if not _valid_source_number_spelling(raw):
        return "invalid_mean_bp"
    try:
        value = Decimal(raw.replace(",", ""))
        converted = float(raw.replace(",", ""))
        if (
            not value.is_finite()
            or (value != 0 and converted == 0)
            or not math.isfinite(converted * 2)
        ):
            return "invalid_mean_bp"
        if value < 0:
            return "negative_bp"
    except (InvalidOperation, OverflowError, ValueError):
        return "invalid_mean_bp"
    return ""


def _valid_source_number_spelling(raw: str) -> bool:
    """Require grouping commas to delimit complete thousands groups."""
    if "_" in raw:
        return False
    return (
        "," not in raw
        or re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d*)?(?:[eE][+-]?\d+)?", raw)
        is not None
    )


def sample_time_mean(
    row: Mapping[str, str], schema: Mapping[str, str | None]
) -> int | None:
    """Return the sample mean BP year used for time filtering summaries."""
    interval = sample_time_interval(row, schema)
    return midpoint_bp_year(interval[0], interval[1]) if interval is not None else None


def sample_time_label(row: Mapping[str, str], schema: Mapping[str, str | None]) -> str:
    """Return the best available human-readable time label."""
    full_date = _clean_text(schema_value(row, schema, "full_date"))
    if full_date:
        return full_date
    interval = sample_time_interval(row, schema)
    if interval is None:
        return ""
    return build_bp_interval_label(interval[0], interval[1])


def schema_value(
    row: Mapping[str, str], schema: Mapping[str, str | None], key: str
) -> str:
    """Read one row value via a schema key while handling optional columns."""
    column_name = schema.get(key)
    if not column_name:
        return ""
    return row.get(column_name, "")


def _clean_text(value: str) -> str:
    return " ".join(value.split()).strip()
