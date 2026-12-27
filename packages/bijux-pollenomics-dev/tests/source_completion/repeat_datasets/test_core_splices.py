"""Check explicit splice support without silently deduplicating source samples."""

from dataclasses import replace
from decimal import Inexact, localcontext
import json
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


def test_decimal_equivalent_horizon_preserves_source_values_and_unit() -> None:
    records, bindings = inputs()
    records["dataset:a"].samples["dataset:a:sample"]["source_depth"] = 10.1
    records["dataset:b"].samples["dataset:b:sample"]["source_depth"] = 10.3
    bindings = (
        replace(bindings[0], depth_offset=0.2),
        replace(bindings[1], depth_offset=0),
    )
    with localcontext() as context:
        context.prec = 2
        context.traps[Inexact] = True
        result = splice_horizons(records, bindings)
    horizon = result["horizons"][0]
    assert horizon["aligned_depth"] == 10.3
    assert horizon["aligned_depth_decimal"] == "10.3"
    assert horizon["source_depth_unit"] == "cm"
    assert [
        (row["source_depth"], row["depth_offset"]) for row in horizon["members"]
    ] == [
        (10.1, 0.2),
        (10.3, 0),
    ]
    assert (
        json.loads(json.dumps(result, allow_nan=False))["horizons"][0][
            "aligned_depth_decimal"
        ]
        == "10.3"
    )


def test_decimal_conflicts_are_not_hidden_by_float_or_context_rounding() -> None:
    records, bindings = inputs()
    for dataset in records.values():
        next(iter(dataset.samples.values()))["source_depth"] = 10**30
    bindings = (
        replace(bindings[0], depth_offset=0.2),
        replace(bindings[1], depth_offset=0.1),
    )
    with localcontext() as context:
        context.prec = 2
        with pytest.raises(ValueError, match="conflicting aligned depths"):
            splice_horizons(records, bindings)
    records["dataset:b"].samples["dataset:b:sample"]["source_depth"] = 10.31
    records["dataset:a"].samples["dataset:a:sample"]["source_depth"] = 10.1
    with pytest.raises(ValueError, match="conflicting aligned depths"):
        splice_horizons(records, (bindings[0], replace(bindings[1], depth_offset=0)))


def test_distinct_horizons_keep_exact_aligned_decimal_even_if_float_collides() -> None:
    records, bindings = inputs()
    for dataset in records.values():
        next(iter(dataset.samples.values()))["source_depth"] = 10**30
    result = splice_horizons(
        records,
        (
            replace(bindings[0], depth_offset=0.2),
            replace(bindings[1], depth_offset=0.1, physical_horizon_id="other"),
        ),
    )
    horizons = result["horizons"]
    assert horizons[0]["aligned_depth"] == horizons[1]["aligned_depth"]
    assert {row["aligned_depth_decimal"] for row in horizons} == {
        "1000000000000000000000000000000.1",
        "1000000000000000000000000000000.2",
    }


def test_equal_decimal_horizon_has_one_numeric_presentation() -> None:
    records, bindings = inputs()
    records["dataset:a"].samples["dataset:a:sample"]["source_depth"] = 9007199254740993
    records["dataset:b"].samples["dataset:b:sample"]["source_depth"] = 9007199254740992
    result = splice_horizons(
        records,
        (replace(bindings[0], depth_offset=0), replace(bindings[1], depth_offset=1.0)),
    )
    members = result["horizons"][0]["members"]
    assert members[0]["aligned_depth"] == members[1]["aligned_depth"]
    assert [row["source_depth"] for row in members] == [
        9007199254740993,
        9007199254740992,
    ]
    assert [type(row["source_depth"]) for row in members] == [int, int]
    assert result["horizons"][0]["aligned_depth_decimal"] == "9007199254740993"


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), True],
)
def test_invalid_offsets_remain_refused(value: Any) -> None:
    records, bindings = inputs()
    with pytest.raises(ValueError, match="finite documented depth offset"):
        splice_horizons(
            records, (replace(bindings[0], depth_offset=value), bindings[1])
        )


def test_missing_and_nonfinite_depths_and_overflow_remain_refused() -> None:
    records, bindings = inputs()
    for depth in (None, float("nan"), float("inf"), True):
        records["dataset:a"].samples["dataset:a:sample"]["source_depth"] = depth
        with pytest.raises(ValueError):
            splice_horizons(records, bindings)
    records["dataset:a"].samples["dataset:a:sample"]["source_depth"] = 1e308
    with pytest.raises(ValueError, match="finite"):
        splice_horizons(
            records, (replace(bindings[0], depth_offset=1e308), bindings[1])
        )


def test_large_cancelling_offsets_use_a_local_exact_context() -> None:
    records, bindings = inputs()
    records["dataset:a"].samples["dataset:a:sample"]["source_depth"] = 1e308
    records["dataset:b"].samples["dataset:b:sample"]["source_depth"] = 0
    with localcontext() as context:
        context.prec = 2
        context.traps[Inexact] = True
        result = splice_horizons(
            records,
            (
                replace(bindings[0], depth_offset=-1e308),
                replace(bindings[1], depth_offset=0),
            ),
        )
    assert result["horizons"][0]["aligned_depth"] == 0
    assert result["supported_layers"] == 1


def test_extreme_but_finite_decimal_difference_does_not_disappear() -> None:
    records, bindings = inputs()
    for dataset in records.values():
        next(iter(dataset.samples.values()))["source_depth"] = 1e308
    with localcontext() as context:
        context.prec = 2
        context.traps[Inexact] = True
        with pytest.raises(ValueError, match="conflicting aligned depths"):
            splice_horizons(
                records,
                (
                    replace(bindings[0], depth_offset=5e-324),
                    replace(bindings[1], depth_offset=0),
                ),
            )
