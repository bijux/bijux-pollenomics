"""Declared regional-axis semantics and conditional decimal mean bounds."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

from jsonschema import Draft202012Validator

from .schema import REGIONAL_AXIS_SCHEMA


def regional_axis_posture(request: dict[str, Any]) -> dict[str, Any]:
    """Return a conditional declaration; source/scientific truth stays separate."""
    if "regional_cover_axis" not in request:
        return {
            "status": "not_declared",
            "limitation": "No axis relationship or shared mean population has been established.",
        }
    value = request["regional_cover_axis"]
    if not isinstance(value, dict) or not Draft202012Validator(
        REGIONAL_AXIS_SCHEMA
    ).is_valid(value):
        raise ValueError("Invalid regional cover axis declaration")
    if "mean_decimal_places" in value and type(value["mean_decimal_places"]) is not int:
        raise ValueError("Regional mean decimal places must be an integer")
    if ("mean_rounding" in value) != ("mean_decimal_places" in value):
        raise ValueError("Regional mean rounding declaration is incomplete")
    evidence = request.get("evidence")
    if not isinstance(evidence, list):
        raise ValueError("Regional axis evidence is missing")  # noqa: TRY004
    for field, role in (
        ("taxonomy_evidence_id", "taxa"),
        ("decision_evidence_id", "decision"),
    ):
        matches = [
            row
            for row in evidence
            if isinstance(row, dict) and row.get("evidence_id") == value[field]
        ]
        if len(matches) != 1 or matches[0].get("role") != role:
            raise ValueError("Regional axis evidence identity or role differs")
    bounded = (
        value["relationship"] == "mutually_exclusive"
        and value["mean_population"] == "identical_replicates"
        and value["replicate_values"] == "exact_parts"
        and value["whole_basis"] == "common_nonnegative_total"
        and value.get("mean_rounding") == "nearest_decimal"
        and "mean_decimal_places" in value
    )
    return {
        "status": "conditional_decimal_contract" if bounded else "unqualified",
        "declaration": dict(value),
        "limitation": "A request declaration is not independent source authentication or scientific approval.",
    }


def validate_regional_mean_axis(request: dict[str, Any], values: list[str]) -> None:
    """Apply only a stated nearest-decimal, same-population partition bound.

    Each nonempty value is treated as a reported mean rounded to the declared
    decimal place; its possible rounding error is half a unit in that place.
    Missing values remain unknown. The rule is conditional on the declaration.
    """
    posture = regional_axis_posture(request)
    if posture["status"] != "conditional_decimal_contract":
        return
    declaration = posture["declaration"]
    places = declaration["mean_decimal_places"]
    scale = 10**places
    observed: list[Fraction] = []
    for text in values:
        if text == "":
            continue
        # Avoid expanding a power of ten for an exact zero with a huge exponent.
        number = Fraction() if Decimal(text).is_zero() else Fraction(text)
        if (number * scale).denominator != 1:
            raise ValueError("Regional mean does not match declared decimal precision")
        observed.append(number)
    total = sum(observed, Fraction())
    tolerance = Fraction(len(observed), 2 * scale)
    if total > 100 + tolerance:
        raise ValueError("Regional exclusive-axis mean exceeds conditional total bound")
    if (
        declaration["coverage"] == "exhaustive"
        and len(observed) == len(values)
        and total < 100 - tolerance
    ):
        raise ValueError(
            "Regional exhaustive-axis mean is below conditional total bound"
        )
