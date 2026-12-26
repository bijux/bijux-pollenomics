"""A same-size substituted roster cannot inherit register correspondence."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.repeat_datasets.sources import (
    bind_collection_metadata,
    reconcile_registered_records,
)


def inputs() -> tuple[
    dict[str, dict[str, Any]],
    dict[str, dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Provide register owners and their independently supplied source rows."""
    dataset = {
        "site_id": "site:a",
        "collection_unit_id": "unit:a",
        "dataset_id": "dataset:a",
        "country_code": "SE",
    }
    sample = dict(dataset, sample_id="sample:a")
    return (
        {"dataset:a": dataset},
        {"sample:a": sample},
        [deepcopy(dataset)],
        [deepcopy(sample)],
    )


def test_exact_native_control_reconciles() -> None:
    registered_datasets, registered_samples, datasets, samples = inputs()
    assert (
        reconcile_registered_records(
            registered_datasets, registered_samples, datasets, samples
        )
        == registered_samples
    )


@pytest.mark.parametrize(("group", "key"), [(2, "dataset_id"), (3, "sample_id")])
def test_count_preserving_identity_substitution_is_refused(
    group: int, key: str
) -> None:
    registered_datasets, registered_samples, datasets, samples = inputs()
    rows = datasets if group == 2 else samples
    rows[0][key] = "substituted"
    with pytest.raises(ValueError, match="rosters differ"):
        reconcile_registered_records(
            registered_datasets, registered_samples, datasets, samples
        )


@pytest.mark.parametrize("group", [2, 3])
@pytest.mark.parametrize("key", ["site_id", "collection_unit_id", "country_code"])
def test_native_owner_reassignment_is_refused(group: int, key: str) -> None:
    registered_datasets, registered_samples, datasets, samples = inputs()
    rows = datasets if group == 2 else samples
    rows[0][key] = "different"
    with pytest.raises(ValueError, match="owner differs"):
        reconcile_registered_records(
            registered_datasets, registered_samples, datasets, samples
        )


def test_collection_method_metadata_keeps_the_native_owner() -> None:
    _, _, datasets, _ = inputs()
    unit = {
        "site_id": "site:a",
        "collection_unit_id": "unit:a",
        "country_code": "SE",
        "source_payload": {"collectiondevice": "source device"},
    }
    assert (
        bind_collection_metadata(datasets, [unit])[0]["collection_unit_metadata"]
        == unit["source_payload"]
    )
    unit["site_id"] = "different-site"
    with pytest.raises(ValueError, match="owner differs"):
        bind_collection_metadata(datasets, [unit])
    with pytest.raises(ValueError, match="roster differs"):
        bind_collection_metadata(datasets, [])


def test_duplicate_source_sample_cannot_inflate_support() -> None:
    registered_datasets, registered_samples, datasets, samples = inputs()
    samples.append(deepcopy(samples[0]))
    with pytest.raises(ValueError, match="repeated source identity"):
        reconcile_registered_records(
            registered_datasets, registered_samples, datasets, samples
        )
