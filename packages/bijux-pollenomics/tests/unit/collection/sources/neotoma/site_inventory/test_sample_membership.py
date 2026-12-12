"""Matched Neotoma datasets must not silently discard sample membership."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.site_inventory.merging import (
    merge_neotoma_site_rows,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.summaries import (
    populate_neotoma_site_summary_fields,
)


def site(samples: object) -> dict:
    dataset = {"datasetid": 3, "datasettype": "pollen"}
    if samples != "absent":
        dataset["samples"] = samples
    return {
        "siteid": 1,
        "collectionunits": [{"collectionunitid": 2, "datasets": [dataset]}],
    }


def sample(sample_id: object, depth: int = 10) -> dict:
    return {
        "sampleid": sample_id,
        "analysisunitid": sample_id,
        "depth": depth,
        "datum": [],
    }


def dataset(row: dict) -> dict:
    return row["collectionunits"][0]["datasets"][0]


def test_distinct_samples_reconcile_and_summary_counts_both() -> None:
    left, right = site([sample(2)]), site([sample(1)])
    inputs = [left, right]
    original = deepcopy(inputs)
    merged = merge_neotoma_site_rows(inputs)
    assert merged == merge_neotoma_site_rows(reversed(inputs))
    assert inputs == original
    assert dataset(merged[0])["samples"] == [sample(1), sample(2)]
    assert merge_neotoma_site_rows([*merged, *inputs]) == merged
    populate_neotoma_site_summary_fields(merged[0])
    assert merged[0]["sample_count"] == 2
    assert merged[0]["analysis_unit_count"] == 2


def test_matching_duplicate_samples_are_idempotent() -> None:
    record = sample(1)
    result = merge_neotoma_site_rows([site([record, record]), site([record])])
    assert dataset(result[0])["samples"] == [record]


@pytest.mark.parametrize("bad", [None, 0, True, 1.5, {}, ""])
def test_missing_or_invalid_sample_identity_is_refused(bad: object) -> None:
    with pytest.raises(ValueError, match="invalid or missing sample ID"):
        merge_neotoma_site_rows([site([sample(1)]), site([sample(bad)])])


def test_conflicting_shared_id_refuses_in_both_orders() -> None:
    first, second = site([sample(1, 10)]), site([sample(1, 20)])
    for rows in ([first, second], [second, first]):
        with pytest.raises(ValueError, match="conflicting sample ID 1"):
            merge_neotoma_site_rows(rows)


@pytest.mark.parametrize("unknown", [None, "absent"])
def test_unavailable_samples_are_not_treated_as_empty(unknown: object) -> None:
    for rows in ([site(unknown), site([])], [site([]), site(unknown)]):
        with pytest.raises(ValueError, match="unavailable or malformed"):
            merge_neotoma_site_rows(rows)
    result = merge_neotoma_site_rows([site(unknown), site(unknown)])
    assert dataset(result[0]).get("samples") is None


def test_empty_populations_stay_empty() -> None:
    assert dataset(merge_neotoma_site_rows([site([]), site([])])[0])["samples"] == []


def test_ambiguous_standalone_population_remains_available_to_summary_policy() -> None:
    row = merge_neotoma_site_rows([site([sample(None)])])[0]
    populate_neotoma_site_summary_fields(row)
    assert row["sample_count"] is None


def test_malformed_sample_population_refuses() -> None:
    with pytest.raises(ValueError, match="malformed sample"):
        merge_neotoma_site_rows([site([sample(1)]), site(["bad"])])


def test_standalone_sample_order_is_idempotent() -> None:
    row = site([sample(2), sample(1)])
    one = merge_neotoma_site_rows([row])
    assert one == merge_neotoma_site_rows([row, row])
    assert dataset(one[0])["samples"] == [sample(1), sample(2)]


def test_standalone_duplicate_sample_conflict_is_refused() -> None:
    with pytest.raises(ValueError, match="conflicting sample ID 1"):
        merge_neotoma_site_rows([site([sample(1, 10), sample(1, 20)])])
