"""Check explicit splice support without silently deduplicating source samples."""

from dataclasses import replace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.repeat_datasets.core_splices import (
    HorizonBinding,
    splice_horizons,
)
from bijux_pollenomics_dev.source_completion.repeat_datasets.records import (
    DatasetRecords,
)


def inputs() -> tuple[dict[str, DatasetRecords], tuple[HorizonBinding, ...]]:
    records = {}
    bindings = []
    for dataset, depth, offset in (("dataset:a", 10, 0), ("dataset:b", 8, 2)):
        sample = dataset + ":sample"
        records[dataset] = DatasetRecords(
            {"site_id": "site:a", "dataset_id": dataset},
            {sample: {"source_depth": depth}},
            {
                sample: [
                    {
                        "source_element": "pollen",
                        "source_element_type": "pollen",
                        "source_value": 5,
                    }
                ]
            },
            {},
        )
        bindings.append(
            HorizonBinding(
                dataset,
                sample,
                "physical-core:a",
                "physical-horizon:a",
                "cm",
                offset,
                "synthetic reviewed source mapping",
            )
        )
    return records, tuple(bindings)


def test_documented_duplicate_horizon_retains_two_ids_but_one_supported_layer() -> None:
    records, bindings = inputs()
    result = splice_horizons(records, bindings)
    assert result["source_samples"] == 2 and result["supported_layers"] == 1
    horizon = result["horizons"][0]
    assert {member["sample_id"] for member in horizon["members"]} == {
        "dataset:a:sample",
        "dataset:b:sample",
    }
    assert horizon["aligned_depth"] == 10
    assert horizon["supported_layer_contribution"] == 1
    assert horizon["measurement_status"] == "matching_literal_vectors"


@pytest.mark.parametrize(
    "change",
    [
        {"depth_offset": None},
        {"source_depth_unit": "m"},
        {"depth_offset": 3},
        {"evidence_reference": ""},
    ],
)
def test_unknown_offset_conflicting_units_or_horizon_refuses_combination(
    change: dict[str, Any],
) -> None:
    records, bindings = inputs()
    with pytest.raises(ValueError):
        splice_horizons(records, (bindings[0], replace(bindings[1], **change)))


def test_equal_vectors_in_distinct_cores_remain_distinct_layers() -> None:
    records, bindings = inputs()
    result = splice_horizons(
        records, (bindings[0], replace(bindings[1], physical_core_id="physical-core:b"))
    )
    assert result["supported_layers"] == 2


def test_declared_horizon_conflicting_measurements_are_not_averaged() -> None:
    records, bindings = inputs()
    records["dataset:b"].measurements["dataset:b:sample"][0]["source_value"] = 7
    result = splice_horizons(records, bindings)
    assert (
        result["horizons"][0]["measurement_status"]
        == "measurement_reconciliation_required"
    )
    assert records["dataset:b"].measurements["dataset:b:sample"][0]["source_value"] == 7


def test_missing_or_repeated_source_binding_cannot_discard_a_raw_id() -> None:
    records, bindings = inputs()
    for incomplete in ((bindings[0],), (bindings[0], bindings[0])):
        with pytest.raises(ValueError, match="source sample roster"):
            splice_horizons(records, incomplete)


def test_review_mapping_cannot_override_an_explicit_source_unit() -> None:
    records, bindings = inputs()
    records["dataset:a"].samples["dataset:a:sample"]["source_depth_unit"] = "m"
    with pytest.raises(ValueError, match="contradicts an explicit source depth unit"):
        splice_horizons(records, bindings)
