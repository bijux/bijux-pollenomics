"""Qualify SEAD dating ranges with their parent analysis-value evidence."""

from __future__ import annotations

from collections.abc import Mapping
import re

from bijux_pollenomics.collection.sources.sead.acquisition.identifiers import (
    optional_sead_identifier,
    required_sead_identifier,
)

_DATE_ROLES = {
    14: "estimated_felling_year",
    15: "unsuccessful_felling_suggestion",
    17: "observed_outermost_ring",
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
    return {
        "analysis_value_id": required_sead_identifier(parent.get("analysis_value_id")),
        "analysis_entity_id": required_sead_identifier(
            parent.get("analysis_entity_id")
        ),
        "value_class_id": class_id,
        "value_class_name": value_class.get("name"),
        "value_class_description": value_class.get("description"),
        "date_role": _DATE_ROLES.get(class_id, "unclassified")
        if class_id is not None
        else "unclassified",
        "analysis_value": parent.get("analysis_value"),
        "is_uncertain": uncertainty,
    }


def dating_parent_interval_refusal(row: Mapping[str, object]) -> str | None:
    """Keep unsuccessful suggestions and unresolved cross-year values contextual."""
    parent = row.get("dating_parent")
    if not isinstance(parent, Mapping):
        return None
    if parent.get("date_role") == "unsuccessful_felling_suggestion":
        return "unsuccessful_dendrochronology_suggestion"
    literal = parent.get("analysis_value")
    if (
        isinstance(literal, str)
        and _CROSS_YEAR_LITERAL.search(literal)
        and (row.get("low_value") is None or row.get("high_value") is None)
    ):
        return "cross_year_source_literal_without_two_bounds"
    return None
