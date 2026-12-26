"""Keep exact captured numeric values distinct from integer count eligibility."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.native_elements import (
    is_native_pollen,
    source_element_status,
)


class NumberToken(str):
    """The spelling of one JSON number, not a measured precision interval."""


def exact_value(value: object, *, present: bool = True) -> dict[str, str | None]:
    """Retain source decimal residues without rounding, filling or estimating."""
    empty: dict[str, str | None] = {
        "numeric_token": None,
        "exact_numeric_value": None,
        "fractional_residue": None,
        "exact_integer": None,
    }
    if not present:
        return {**empty, "numeric_status": "not_provided_by_source"}
    if value is None:
        return {**empty, "numeric_status": "source_null"}
    if not isinstance(value, NumberToken):
        return {**empty, "numeric_status": "non_numeric"}
    if len(value) > 256:
        raise ValueError("Source number exceeds the bounded precision domain")
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("Invalid source numeric token") from error
    exponent = number.as_tuple().exponent
    if not number.is_finite() or not isinstance(exponent, int) or abs(exponent) > 1024:
        raise ValueError("Source number is nonfinite or outside the precision domain")
    fraction = Fraction(number)
    integer = int(fraction)
    return {
        "numeric_token": value,
        "exact_numeric_value": str(number),
        "fractional_residue": str(fraction - integer),
        "exact_integer": str(integer) if fraction.denominator == 1 else None,
        "numeric_status": "negative"
        if fraction < 0
        else "fractional"
        if fraction.denominator != 1
        else "nonnegative_integer",
    }


def classify_measurement(
    record: dict[str, Any], native_token: object, *, value_present: bool = True
) -> dict[str, Any]:
    """Classify the actual source-reader result; pollen labels alone admit no sum."""
    row = record["source_observation"]
    exact = exact_value(native_token, present=value_present)
    pollen_status = source_element_status(
        row["source_element"], row["source_element_type"]
    )
    literal_pollen = is_native_pollen(row["source_element"], row["source_element_type"])
    candidate = record["count_status"] == "count_candidate"
    if candidate and (
        exact["numeric_status"] != "nonnegative_integer"
        or int(str(exact["exact_integer"])) != record["typed_count"]
    ):
        raise ValueError("Reader count differs from the exact native numeric token")
    if not candidate:
        disposition = "reader_refused"
    elif not literal_pollen:
        disposition = "non_pollen_or_unresolved_element"
    elif (
        isinstance(row["source_unit"], str)
        and row["source_unit"].strip() == "NISP digitized"
    ):
        disposition = "digitized_pollen_integer_candidate"
    else:
        disposition = "native_pollen_integer_candidate"
    return {
        **{
            key: row[key]
            for key in (
                "observation_id",
                "sample_id",
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
                "variable_id",
                "source_taxon_id",
                "source_reported_name",
                "source_element",
                "source_element_type",
                "source_ecological_group",
                "source_taxon_group",
                "source_context",
                "source_unit",
            )
        },
        **exact,
        "source_locator": json.dumps(record["source_locator"], sort_keys=True),
        "source_payload_json": json.dumps(
            row["source_payload"], ensure_ascii=False, sort_keys=True
        ),
        "reader_count_status": record["count_status"],
        "reader_count_reasons": record["count_reason_codes"],
        "reader_typed_count": str(record["typed_count"])
        if record["typed_count"] is not None
        else None,
        "source_element_status": pollen_status,
        "native_pollen_status": "literal_source_pollen"
        if literal_pollen
        else "not_literal_source_pollen",
        "accounting_disposition": disposition,
        "denominator_admission": "not_admitted",
        "original_rounding_precision": "not_supplied_by_numeric_token",
        "supplementary_scan_status": "unresolved_without_source_protocol",
    }


def summarize_sample(
    sample: dict[str, Any],
    observations: list[dict[str, Any]],
    *,
    source_use_status: str = "permitted",
) -> dict[str, Any]:
    """Retain every registered sample, including those with no observations."""
    for row in observations:
        if any(
            row[key] != sample[key]
            for key in (
                "sample_id",
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
            )
        ):
            raise ValueError("Observation differs from its registered sample owner")
    if source_use_status not in {"permitted", "blocked"}:
        raise ValueError("An explicit count-use outcome is required")
    if source_use_status == "blocked":
        if any(
            row["accounting_disposition"] != "source_use_blocked"
            for row in observations
        ):
            raise ValueError("Blocked sample contains materialized numeric records")
        from .schema import SAMPLE_INTEGERS, SAMPLE_TEXT

        return {
            **dict.fromkeys(SAMPLE_TEXT),
            **dict.fromkeys(SAMPLE_INTEGERS),
            **{
                key: sample[key]
                for key in (
                    "sample_id",
                    "dataset_id",
                    "collection_unit_id",
                    "site_id",
                    "country_code",
                )
            },
            "source_owner_disposition": sample.get("source_owner_disposition"),
            "retained_screen_status": sample["screen_status"],
            "current_screen_status": "not_reassessed_for_observed_counts",
            "source_use_status": "blocked",
            "source_use_reason": sample["source_use_reason"],
            "observation_rows": len(observations),
            "blocked_observation_rows": len(observations),
            "sum_scope": "not_materialized_without_source_use_authority",
            "terrestrial_denominator_status": "not_admitted",
            "pooling_status": "not_materialized",
        }
    dispositions = Counter(row["accounting_disposition"] for row in observations)
    components = Counter(
        (row["variable_id"], json.dumps(row["source_unit"], sort_keys=True))
        for row in observations
    )
    if sum(dispositions.values()) != len(observations):
        raise ValueError("Observation dispositions do not partition the sample")
    sums: dict[str, Fraction] = {}
    candidates: dict[str, int] = {}
    pollen_candidates: dict[str, int] = {}
    fractional_pollen: dict[str, Fraction] = {}
    pollen_source_values: dict[str, Fraction] = {}
    for row in observations:
        unit = json.dumps(row["source_unit"], ensure_ascii=False)
        if row["exact_numeric_value"] is not None:
            sums[unit] = sums.get(unit, Fraction()) + Fraction(
                Decimal(row["exact_numeric_value"])
            )
            if row["native_pollen_status"] == "literal_source_pollen":
                pollen_source_values[unit] = pollen_source_values.get(
                    unit, Fraction()
                ) + Fraction(Decimal(row["exact_numeric_value"]))
        if row["reader_count_status"] == "count_candidate":
            candidates[unit] = candidates.get(unit, 0) + int(row["reader_typed_count"])
            if row["native_pollen_status"] == "literal_source_pollen":
                pollen_candidates[unit] = pollen_candidates.get(unit, 0) + int(
                    row["reader_typed_count"]
                )
        if (
            row["native_pollen_status"] == "literal_source_pollen"
            and row["numeric_status"] == "fractional"
        ):
            fractional_pollen[unit] = fractional_pollen.get(
                unit, Fraction()
            ) + Fraction(Decimal(row["exact_numeric_value"]))
    return {
        **{
            key: sample[key]
            for key in (
                "sample_id",
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
            )
        },
        "source_owner_disposition": sample.get("source_owner_disposition"),
        "source_use_status": "permitted",
        "source_use_reason": None,
        "blocked_observation_rows": 0,
        "retained_screen_status": sample["screen_status"],
        "observation_rows": len(observations),
        "reader_count_candidate_rows": sum(
            row["reader_count_status"] == "count_candidate" for row in observations
        ),
        "reader_refused_rows": dispositions["reader_refused"],
        "native_pollen_integer_rows": dispositions["native_pollen_integer_candidate"],
        "digitized_pollen_integer_rows": dispositions[
            "digitized_pollen_integer_candidate"
        ],
        "non_pollen_or_unresolved_rows": dispositions[
            "non_pollen_or_unresolved_element"
        ],
        "fractional_pollen_rows": sum(
            row["numeric_status"] == "fractional"
            and row["native_pollen_status"] == "literal_source_pollen"
            for row in observations
        ),
        "reported_sums_by_exact_unit": json.dumps(
            {unit: str(total) for unit, total in sorted(sums.items())}, sort_keys=True
        ),
        "reader_candidate_sums_by_exact_unit": json.dumps(candidates, sort_keys=True),
        "pollen_candidate_sums_by_exact_unit": json.dumps(
            pollen_candidates, sort_keys=True
        ),
        "reported_pollen_source_values_by_exact_unit": json.dumps(
            {unit: str(value) for unit, value in pollen_source_values.items()},
            sort_keys=True,
        ),
        "excluded_fractional_pollen_source_values_by_exact_unit": json.dumps(
            {unit: str(value) for unit, value in fractional_pollen.items()},
            sort_keys=True,
        ),
        "sum_scope": "reported_source_values_not_original_grains_or_a_pollen_denominator",
        "terrestrial_denominator_status": "unresolved_source_decision_required",
        "repeated_variable_unit_groups": json.dumps(
            [
                {
                    "variable_id": key[0],
                    "source_unit_json": key[1],
                    "observation_rows": count,
                }
                for key, count in sorted(components.items())
                if count > 1
            ],
            sort_keys=True,
        ),
        "pooling_status": "no_joint_pollen_denominator_or_duplicate_independence_admitted",
    }
