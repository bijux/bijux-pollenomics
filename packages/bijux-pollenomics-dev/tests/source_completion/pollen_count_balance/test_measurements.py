"""Adverse controls for exact values, element admission and sample ownership."""

from __future__ import annotations

import json
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.materialization.counts import assess_count
from bijux_pollenomics.collection.sources.neotoma.relational.variables import (
    unit_family,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.measurements import (
    NumberToken,
    classify_measurement,
    exact_value,
    summarize_sample,
)


def record(
    value: object = 2, unit: str = "NISP", element: str = "pollen"
) -> dict[str, Any]:
    """Use the actual count reader on a source-projection control."""
    row = {
        "observation_id": "observation",
        "sample_id": "sample",
        "dataset_id": "dataset",
        "collection_unit_id": "unit",
        "site_id": "site",
        "country_code": "SE",
        "variable_id": "variable",
        "source_taxon_id": 1,
        "source_reported_name": "Betula",
        "source_element": element,
        "source_element_type": element,
        "source_ecological_group": "tree",
        "source_taxon_group": "vascular plant",
        "source_context": None,
        "source_unit": unit,
        "source_value": value,
        "source_payload": {"value": value, "units": unit},
        "detection_status": "source_null" if value is None else "reported_value",
        "unit_family": unit_family(unit),
    }
    assessment = assess_count(row)
    return {
        "source_observation": row,
        "source_locator": {"path": "part", "row": 0},
        "count_status": assessment.status,
        "typed_count": assessment.exact_count,
        "count_reason_codes": [] if assessment.reason is None else [assessment.reason],
    }


def sample() -> dict[str, Any]:
    return {
        "sample_id": "sample",
        "dataset_id": "dataset",
        "collection_unit_id": "unit",
        "site_id": "site",
        "country_code": "SE",
        "screen_status": "necessary_candidate",
    }


@pytest.mark.parametrize(
    "token,residue,status",
    [
        ("0", "0", "nonnegative_integer"),
        ("12.00", "0", "nonnegative_integer"),
        ("2.125", "1/8", "fractional"),
        ("-0.25", "-1/4", "negative"),
        (
            "1e-50",
            "1/100000000000000000000000000000000000000000000000000",
            "fractional",
        ),
    ],
)
def test_exact_residues(token: str, residue: str, status: str) -> None:
    result = exact_value(NumberToken(token))
    assert result["numeric_token"] == token
    assert result["fractional_residue"] == residue
    assert result["numeric_status"] == status


@pytest.mark.parametrize(
    "value,status", [(None, "source_null"), (True, "non_numeric"), ("2", "non_numeric")]
)
def test_unavailable_values_are_not_numeric(value: object, status: str) -> None:
    assert exact_value(value)["numeric_status"] == status
    assert exact_value(value)["exact_integer"] is None
    assert (
        exact_value(value, present=False)["numeric_status"] == "not_provided_by_source"
    )


@pytest.mark.parametrize("token", ["NaN", "Infinity", "1e-1025", "1" * 257])
def test_unsupported_precision_is_refused(token: str) -> None:
    with pytest.raises(ValueError):
        exact_value(NumberToken(token))


def test_actual_reader_included_and_unavailable_measurements() -> None:
    included = classify_measurement(record(), NumberToken("2"))
    unavailable = classify_measurement(record(None), None)
    assert included["accounting_disposition"] == "native_pollen_integer_candidate"
    assert included["reader_typed_count"] == "2"
    assert included["denominator_admission"] == "not_admitted"
    assert unavailable["accounting_disposition"] == "reader_refused"
    assert unavailable["reader_count_reasons"] == ["source_null"]
    assert unavailable["reader_typed_count"] is None


def test_fractional_and_digitized_values_are_separate() -> None:
    fractional = classify_measurement(record(2.125), NumberToken("2.125"))
    digitized = classify_measurement(record(2, "NISP digitized"), NumberToken("2"))
    assert fractional["accounting_disposition"] == "reader_refused"
    assert fractional["fractional_residue"] == "1/8"
    assert digitized["accounting_disposition"] == "digitized_pollen_integer_candidate"
    assert digitized["denominator_admission"] == "not_admitted"


def test_native_numeric_precision_loss_cannot_become_a_count() -> None:
    with pytest.raises(ValueError, match="exact native"):
        classify_measurement(record(2), NumberToken("2.000000000000000000001"))


def test_tracers_change_source_sum_but_not_pollen_candidate_sum() -> None:
    pollen = classify_measurement(record(), NumberToken("2"))
    tracer = classify_measurement(record(1000, element="spore"), NumberToken("1000"))
    result = summarize_sample(sample(), [pollen, tracer])
    assert result["native_pollen_integer_rows"] == 1
    assert result["non_pollen_or_unresolved_rows"] == 1
    assert result["reader_count_candidate_rows"] == 2
    assert json.loads(result["reported_sums_by_exact_unit"]) == {'"NISP"': "1002"}
    assert json.loads(result["pollen_candidate_sums_by_exact_unit"]) == {'"NISP"': 2}
    assert (
        result["terrestrial_denominator_status"]
        == "unresolved_source_decision_required"
    )


def test_equal_size_sample_swap_fails_owner_reconciliation() -> None:
    row = classify_measurement(record(), NumberToken("2"))
    row["collection_unit_id"] = "other-unit"
    with pytest.raises(ValueError, match="sample owner"):
        summarize_sample(sample(), [row])


def test_empty_sample_is_retained_and_units_never_combined() -> None:
    assert summarize_sample(sample(), [])["observation_rows"] == 0
    row = classify_measurement(record(2, "ml"), NumberToken("2"))
    assert row["reader_count_reasons"] == ["source_unit_is_not_count"]
    result = summarize_sample(
        sample(), [row, classify_measurement(record(), NumberToken("2"))]
    )
    assert json.loads(result["reported_sums_by_exact_unit"]) == {
        '"ml"': "2",
        '"NISP"': "2",
    }


def test_blocked_sample_numeric_states_are_unknown_instead_of_zero() -> None:
    owner = {**sample(), "source_use_reason": "current_public_download_unavailable"}
    blocked = {**owner, "accounting_disposition": "source_use_blocked"}
    result = summarize_sample(owner, [blocked], source_use_status="blocked")
    assert result["observation_rows"] == result["blocked_observation_rows"] == 1
    for field in (
        "reader_count_candidate_rows",
        "reader_refused_rows",
        "fractional_pollen_rows",
        "reported_sums_by_exact_unit",
        "pollen_candidate_sums_by_exact_unit",
    ):
        assert result[field] is None
    assert result["source_use_status"] == "blocked"
    assert result["current_screen_status"] == "not_reassessed_for_observed_counts"
    with pytest.raises(ValueError, match="materialized numeric"):
        summarize_sample(
            owner,
            [classify_measurement(record(), NumberToken("2"))],
            source_use_status="blocked",
        )


@pytest.mark.parametrize("element", ["Pollen", " pollen ", "POLLEN"])
def test_review_normalization_does_not_admit_native_pollen_or_its_sums(
    element: str,
) -> None:
    row = classify_measurement(record(2, element=element), NumberToken("2"))
    assert row["source_element_status"] == "source_label_pollen"
    assert row["native_pollen_status"] == "not_literal_source_pollen"
    assert row["accounting_disposition"] == "non_pollen_or_unresolved_element"
    summary = summarize_sample(sample(), [row])
    assert summary["native_pollen_integer_rows"] == 0
    assert summary["non_pollen_or_unresolved_rows"] == 1
    assert json.loads(summary["pollen_candidate_sums_by_exact_unit"]) == {}
    assert json.loads(summary["reported_pollen_source_values_by_exact_unit"]) == {}
    fractional = classify_measurement(
        record(2.125, element=element), NumberToken("2.125")
    )
    summary = summarize_sample(sample(), [fractional])
    assert summary["fractional_pollen_rows"] == 0
    assert (
        json.loads(summary["excluded_fractional_pollen_source_values_by_exact_unit"])
        == {}
    )
