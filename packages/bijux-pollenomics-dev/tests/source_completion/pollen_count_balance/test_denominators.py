"""Percentage constraints do not recover a unique original pollen sum."""

import pytest

from bijux_pollenomics_dev.source_completion.pollen_count_balance.denominators import (
    combine_scan_totals,
    dataset_constraints,
    percentage_candidates,
)


def test_rounded_percentage_can_have_multiple_denominators() -> None:
    assert percentage_candidates(
        1, "1", 0, (80, 100, 120, 200), rounding="half_even"
    ) == (80, 100, 120)


def test_declared_half_even_ties_are_exact() -> None:
    assert percentage_candidates(1, "0", 0, (200,), rounding="half_even") == (200,)
    assert percentage_candidates(1, "1", 0, (200,), rounding="half_even") == ()


@pytest.mark.parametrize("rounding", ["unknown", "half_up", ""])
def test_unknown_rounding_cannot_select_a_sum(rounding: str) -> None:
    with pytest.raises(ValueError):
        percentage_candidates(1, "1", 0, (100,), rounding=rounding)


def test_shared_and_distinct_supplementary_denominators() -> None:
    assert (
        combine_scan_totals(100, 5, source_protocol="receipt", shared_denominator=True)
        == 105
    )
    assert (
        combine_scan_totals(100, 5, source_protocol="receipt", shared_denominator=False)
        is None
    )
    assert (
        combine_scan_totals(100, 5, source_protocol=None, shared_denominator=True)
        is None
    )
    assert (
        combine_scan_totals(100, 5, source_protocol=None, shared_denominator=None)
        is None
    )


def test_source_note_assumed_sum_is_not_a_measured_denominator() -> None:
    note = (
        "Data were digitized from the pollen diagram in Figure 1, von Post (1918). "
        "According to the text, the pollen sum included all trees except Corylus, whose percentages "
        "were based on the sum of the other types. The raw digitized tree sums, which varied from "
        "94.5-100.5%, were adjusted to sum to 100%. These percentages were multiplied times a "
        "pollen sum of 200 to back calculate the counts. The actual pollen sums were not indicated "
        "on the pollen diagram or in the text."
    )
    dataset = {
        "dataset_id": "neotoma:dataset:44727",
        "collection_unit_id": "unit",
        "site_id": "site",
        "country_code": "SE",
        "source_payload": {"datasetnotes": note},
    }
    row = dataset_constraints(dataset, has_digitized=True)
    assert row["source_backcalculation_sum"] == 200
    assert row["original_terrestrial_sum"] is None
    assert row["denominator_admission"] == "not_admitted"
    assert row["source_tree_sum_excludes_corylus"] is True
    dataset["dataset_id"] = "another-dataset"
    assert (
        dataset_constraints(dataset, has_digitized=True)["source_backcalculation_sum"]
        is None
    )
