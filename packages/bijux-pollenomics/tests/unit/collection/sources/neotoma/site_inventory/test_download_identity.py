"""A site inventory must not silently collapse full dataset downloads."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.site_inventory import (
    build_neotoma_site_rows_from_downloads,
)


def download(dataset_id: object, sample_id: int) -> dict:
    return {
        "site": {
            "siteid": 1,
            "sitename": "Synthetic site",
            "collectionunit": {
                "collectionunitid": 2,
                "collectionunit": "Core",
                "dataset": {
                    "datasetid": dataset_id,
                    "datasettype": "pollen",
                    "samples": [{"sampleid": sample_id}],
                },
            },
        }
    }


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("same_payload", [False, True])
def test_duplicate_dataset_rows_refuse_in_all_orders(
    reverse: bool, same_payload: bool
) -> None:
    first = download(3, 11)
    second = deepcopy(first) if same_payload else download("03", 22)
    rows = [first, second]
    if reverse:
        rows.reverse()
    original = deepcopy(rows)
    with pytest.raises(ValueError, match="duplicate dataset"):
        build_neotoma_site_rows_from_downloads(iter(rows))
    assert rows == original


def test_distinct_datasets_keep_all_samples_and_source_values() -> None:
    rows = [download(3, 11), download(4, 22)]
    original = deepcopy(rows)
    out = build_neotoma_site_rows_from_downloads(iter(rows))
    assert rows == original
    site = out[0]
    assert site["dataset_count"] == 2
    assert site["sample_count"] == 2
    datasets = site["collectionunits"][0]["datasets"]
    assert [(row["datasetid"], row["samples"]) for row in datasets] == [
        (3, [{"sampleid": 11}]),
        (4, [{"sampleid": 22}]),
    ]


def test_invalid_or_conflicting_dataset_identity_refuses() -> None:
    missing = download(None, 11)
    conflicting = download(3, 11)
    conflicting["site"]["dataset"] = {"datasetid": 4}
    for value in (missing, conflicting):
        with pytest.raises(ValueError, match="identify exactly one dataset"):
            build_neotoma_site_rows_from_downloads([value])
