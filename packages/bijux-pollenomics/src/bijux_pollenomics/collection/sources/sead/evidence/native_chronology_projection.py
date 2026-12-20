"""Validate optional native chronology rows against their direct projection."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial
from typing import Any

from bijux_pollenomics.collection.sources.sead.acquisition.identifiers import (
    optional_sead_identifier,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _source_year_value,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.values import (
    parse_optional_int,
)
from bijux_pollenomics.core.text import clean_optional_text

_ID_FIELDS = {
    "dating_range": ("analysis_value_id", "age_type_id", "dating_uncertainty_id"),
    "relative_period": ("relative_age_id", "dating_uncertainty_id", "method_id"),
    "analysis_entity_age": ("chronology_id",),
    "geochronology": ("dating_lab_id", "dating_uncertainty_id"),
    "dendrochronology": (
        "age_type_id",
        "dating_uncertainty_id",
        "dendro_lookup_id",
        "season_id",
    ),
}
_INTEGER_FIELDS = {
    "dating_range": (),
    "relative_period": (),
    "analysis_entity_age": ("age", "age_older", "age_younger"),
    "geochronology": ("age", "error_older", "error_younger"),
    "dendrochronology": (),
}
_YEAR_FIELDS = {
    "dating_range": ("low_value", "high_value"),
    "dendrochronology": ("age_older", "age_younger"),
}
_TEXT_FIELDS = {
    "dating_range": ("low_qualifier", "high_qualifier"),
    "relative_period": ("notes",),
    "analysis_entity_age": ("dating_specifier", "age_range"),
    "geochronology": ("lab_number", "notes"),
    "dendrochronology": ("age_range",),
}


def validate_native_chronology_projection(
    kind: str,
    primary_key: str,
    source_id: str,
    native: object,
    projected: Mapping[str, object],
) -> None:
    """Check only native-owned fields; retain unknown native columns unchanged.

    The primary key is a native integer. Other IDs use the site inventory's
    exact identifier parser; years use its bounded year/rounding policy, text
    uses its whitespace normalization, and dating-range flags use its Boolean
    projection. Unknown native fields are retained without interpretation.
    Lookup labels, time-basis policy and external acquisition identity need
    separate evidence; the optional native row does not authenticate its source.
    """
    if not isinstance(native, dict):
        raise ValueError("SEAD native chronology row is invalid")
    key = native.get(primary_key)
    if type(key) is not int or key < 0 or str(key) != source_id:
        raise ValueError("SEAD native chronology primary key differs")
    checks: dict[str, Callable[[Any], object]] = {primary_key: optional_sead_identifier}
    if kind != "dating_range":
        checks["analysis_entity_id"] = optional_sead_identifier
    checks.update(dict.fromkeys(_ID_FIELDS[kind], optional_sead_identifier))
    checks.update(dict.fromkeys(_INTEGER_FIELDS[kind], parse_optional_int))
    checks.update(dict.fromkeys(_TEXT_FIELDS[kind], clean_optional_text))
    age_type = projected.get("age_type")
    for field in _YEAR_FIELDS.get(kind, ()):
        if not isinstance(age_type, str):
            raise ValueError("SEAD native chronology age type is missing")
        checks[field] = partial(_source_year_value, age_type=age_type, bounded=True)
    if kind == "dating_range":
        checks.update(dict.fromkeys(("low_is_uncertain", "high_is_uncertain"), bool))
    for field, convert in checks.items():
        try:
            expected = convert(native.get(field))
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"SEAD native chronology field is invalid: {field}"
            ) from error
        actual = projected.get(field)
        if (
            field not in projected
            or type(actual) is not type(expected)
            or actual != expected
        ):
            raise ValueError(f"SEAD native chronology projection differs: {field}")
