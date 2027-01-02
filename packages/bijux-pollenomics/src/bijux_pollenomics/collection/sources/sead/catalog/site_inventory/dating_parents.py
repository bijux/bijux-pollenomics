"""Qualify SEAD dating ranges with their parent analysis-value evidence."""

from __future__ import annotations

from collections.abc import Mapping
import re

from bijux_pollenomics.collection.sources.sead.acquisition.identifiers import (
    optional_sead_identifier,
    required_sead_identifier,
)

from .values import parse_optional_int

_DATE_ROLES = {
    14: ("Estimated felling year", "estimated_felling_year"),
    15: ("Possible estimated felling year", "unsuccessful_felling_suggestion"),
    17: ("Outermost tree-ring date", "observed_outermost_ring"),
}
_CROSS_YEAR_LITERAL = re.compile(r"\b[0-9]{3,4}\s*/\s*[0-9]{1,4}\b")


def dating_parent_evidence(
    parent: Mapping[str, object], value_class: Mapping[str, object]
) -> dict[str, object]:
    """Retain source class, literal and tri-state uncertainty independently."""
    class_id = optional_sead_identifier(parent.get("value_class_id"))
    if value_class and class_id != required_sead_identifier(
        value_class.get("value_class_id")
    ):
        raise ValueError("SEAD dating parent value class identity differs")
    uncertainty = parent.get("is_uncertain")
    if uncertainty is not None and type(uncertainty) is not bool:
        raise ValueError("SEAD dating parent uncertainty must be true, false or null")
    known_class = _DATE_ROLES.get(class_id) if class_id is not None else None
    name = value_class.get("name")
    if known_class is not None and name != known_class[0]:
        raise ValueError(
            "SEAD dating parent role differs from the source class declaration"
        )
    return {
        "analysis_value_id": required_sead_identifier(parent.get("analysis_value_id")),
        "analysis_entity_id": required_sead_identifier(
            parent.get("analysis_entity_id")
        ),
        "value_class_id": class_id,
        "value_class_name": name,
        "value_class_description": value_class.get("description"),
        "date_role": known_class[1] if known_class is not None else "unclassified",
        "analysis_value": parent.get("analysis_value"),
        "is_uncertain": uncertainty,
    }


def dating_endpoint_uncertainty(row: Mapping[str, object]) -> dict[str, bool | None]:
    """Retain native endpoint flags without interpreting a missing flag as false."""
    result: dict[str, bool | None] = {}
    for key in ("low_is_uncertain", "high_is_uncertain"):
        value = row.get(key)
        if value is not None and type(value) is not bool:
            raise ValueError("SEAD endpoint uncertainty must be true, false or null")
        result[key] = value
    return result


def dating_parent_interval_refusal(row: Mapping[str, object]) -> str | None:
    """Keep unsuccessful suggestions and unresolved cross-year values contextual."""
    parent = row.get("dating_parent")
    if not isinstance(parent, Mapping):
        return None
    if parent.get("date_role") == "unsuccessful_felling_suggestion":
        return "unsuccessful_dendrochronology_suggestion"
    literal = parent.get("analysis_value")
    if isinstance(literal, str) and _CROSS_YEAR_LITERAL.search(literal):
        low = parse_optional_int(row.get("low_value"))
        high = parse_optional_int(row.get("high_value"))
        if low is None or high is None or low == high:
            return "cross_year_source_literal_without_two_bounds"
    return None
