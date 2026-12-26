"""Refuse source-owner substitutions and keep ungranted depths unavailable."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.repeat_datasets.metadata import (
    bind_permitted_metadata,
)


def inputs() -> tuple[
    list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[Any, Any]]
]:
    """Provide one source sample and a separately evaluated metadata projection."""
    owner = {
        "dataset_id": "neotoma:dataset:1",
        "site_id": "neotoma:site:2",
        "collection_unit_id": "neotoma:collection-unit:3",
    }
    dataset = dict(owner, source_payload={"datasetnotes": "retained note"})
    sample: dict[str, Any] = dict(
        owner,
        sample_id="neotoma:sample:4",
        source_depth=10,
        source_thickness=None,
        source_analysis_unit_id=5,
        source_payload={"depth": 10, "analysisunitid": 5},
    )
    projection = {
        "dataset_id": 1,
        "site_id": 2,
        "collection_unit_id": 3,
        "dataset": {"datasetnotes": {"present": True, "value": "retained note"}},
        "samples": {
            "4": {
                name: {
                    "present": name in sample["source_payload"],
                    "value": sample["source_payload"].get(name),
                }
                for name in (
                    "depth",
                    "thickness",
                    "analysisunitid",
                    "depthunits",
                    "depthunit",
                    "depth_unit",
                    "depth_units",
                )
            }
        },
    }
    return [dataset], [sample], {owner["dataset_id"]: projection}


def test_permitted_projection_retains_support_and_explicit_method_scope() -> None:
    datasets, samples, permitted = inputs()
    bind_permitted_metadata(datasets, samples, permitted)
    assert samples[0]["source_depth"] == 10
    assert datasets[0]["source_payload"]["datasetnotes"] == "retained note"
    assert (
        datasets[0]["collection_unit_metadata_status"] == "not_in_permitted_projection"
    )


def test_no_metadata_grant_does_not_become_a_zero_or_source_absence_claim() -> None:
    datasets, samples, _ = inputs()
    bind_permitted_metadata(datasets, samples, {})
    assert samples[0]["sample_id"] == "neotoma:sample:4"
    assert samples[0]["source_depth"] is None
    assert samples[0]["source_payload"] == {}


@pytest.mark.parametrize("field", ["dataset_id", "site_id", "collection_unit_id"])
def test_same_size_foreign_metadata_owner_is_refused(field: str) -> None:
    datasets, samples, permitted = inputs()
    permitted["neotoma:dataset:1"][field] = 99
    with pytest.raises(ValueError, match="owner differs"):
        bind_permitted_metadata(datasets, samples, permitted)


def test_substituted_sample_id_and_changed_support_are_refused() -> None:
    datasets, samples, permitted = inputs()
    changed = deepcopy(permitted)
    changed["neotoma:dataset:1"]["samples"]["99"] = changed["neotoma:dataset:1"][
        "samples"
    ].pop("4")
    with pytest.raises(ValueError, match="roster differs"):
        bind_permitted_metadata(datasets, samples, changed)
    permitted["neotoma:dataset:1"]["samples"]["4"]["depth"]["value"] = True
    with pytest.raises(ValueError, match="support differs"):
        bind_permitted_metadata(datasets, samples, permitted)


@pytest.mark.parametrize(
    "field", ["depthunits", "depthunit", "depth_unit", "depth_units"]
)
def test_explicit_unit_alias_is_source_bound(field: str) -> None:
    datasets, samples, permitted = inputs()
    samples[0]["source_payload"][field] = "mm"
    permitted["neotoma:dataset:1"]["samples"]["4"][field] = {
        "present": True,
        "value": "mm",
    }
    bind_permitted_metadata(datasets, samples, permitted)
    assert samples[0]["source_payload"][field] == "mm"
    datasets, samples, permitted = inputs()
    samples[0]["source_payload"][field] = "mm"
    with pytest.raises(ValueError, match="depth-unit declaration differs"):
        bind_permitted_metadata(datasets, samples, permitted)
