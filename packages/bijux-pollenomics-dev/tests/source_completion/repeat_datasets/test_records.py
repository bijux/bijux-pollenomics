"""Check native owner boundaries and preserve typed repeat evidence."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.repeat_datasets.records import (
    dataset_records,
)


def records() -> tuple[list[dict[str, Any]], ...]:
    """Provide a complete owner chain with a reported zero and literal age."""
    owner = {
        "site_id": "site:a",
        "collection_unit_id": "unit:a",
        "dataset_id": "dataset:a",
        "country_code": "SE",
    }
    return (
        [owner],
        [dict(owner, sample_id="sample:a", source_depth=2)],
        [
            dict(
                owner,
                observation_id="observation:a",
                sample_id="sample:a",
                source_taxon_id=1,
                source_element="pollen",
                source_element_type="pollen",
                source_unit="NISP",
                source_value=0,
            )
        ],
        [
            dict(
                owner,
                chronology_claim_id="claim:a",
                subject_id="sample:a",
                subject_type="sample",
                source_age_value=100,
            )
        ],
    )


@pytest.mark.parametrize(
    ("group", "key"),
    [
        (0, "dataset_id"),
        (1, "sample_id"),
        (2, "observation_id"),
        (3, "chronology_claim_id"),
    ],
)
def test_duplicate_and_missing_id_refused(group: int, key: str) -> None:
    groups = records()
    groups[group].append(deepcopy(groups[group][0]))
    with pytest.raises(ValueError, match="repeated source identity"):
        dataset_records(*groups)
    groups[group].pop()
    groups[group][0][key] = None
    with pytest.raises(ValueError, match="source identity"):
        dataset_records(*groups)


@pytest.mark.parametrize("group", [1, 2, 3])
@pytest.mark.parametrize("key", ["site_id", "collection_unit_id", "country_code"])
def test_changed_owner_refused(group: int, key: str) -> None:
    groups = records()
    groups[group][0][key] = "different"
    with pytest.raises(ValueError, match="ownership differs"):
        dataset_records(*groups)


@pytest.mark.parametrize("depth", [True, "2", float("inf"), float("nan")])
def test_invalid_depth_refused(depth: object) -> None:
    groups = records()
    groups[1][0]["source_depth"] = depth
    with pytest.raises(ValueError, match="finite native number"):
        dataset_records(*groups)


def test_same_depth_retains_all_ids_and_null_remains_unpaired() -> None:
    groups = records()
    groups[1].extend(
        [
            dict(groups[1][0], sample_id="sample:b"),
            dict(groups[1][0], sample_id="sample:c", source_depth=None),
        ]
    )
    result = dataset_records(*groups)["dataset:a"]
    assert result.depths() == {2: ["sample:a", "sample:b"]}
    assert len(result.samples) == 3


def test_zero_fraction_type_and_row_multiplicity_remain_distinct() -> None:
    groups = records()
    original = dataset_records(*groups)["dataset:a"].vector(
        "sample:a", pollen_only=True
    )
    groups[2][0]["source_taxon_id"] = True
    altered = dataset_records(*groups)["dataset:a"].vector("sample:a", pollen_only=True)
    assert original != altered
    groups[2].extend(
        [
            dict(groups[2][0], observation_id="observation:b"),
            dict(groups[2][0], observation_id="observation:c", source_value=0.5),
        ]
    )
    vector = dataset_records(*groups)["dataset:a"].vector("sample:a", pollen_only=True)
    assert sum(vector.values()) == 3
    assert any('"source_value":0.5' in key for key in vector)
    assert vector != dataset_records(*groups)["dataset:a"].vector(
        "missing", pollen_only=True
    )


def test_changed_age_preserves_source_support() -> None:
    groups = records()
    before = dataset_records(*deepcopy(groups))["dataset:a"]
    groups[3][0]["source_age_value"] = 200
    after = dataset_records(*groups)["dataset:a"]
    assert before.age_claims("sample:a") != after.age_claims("sample:a")
    assert before.samples == after.samples
    assert before.vector("sample:a", pollen_only=True) == after.vector(
        "sample:a", pollen_only=True
    )


def test_distinct_exact_source_values_cannot_match_after_float_projection() -> None:
    groups = records()
    groups[2][0]["source_value"] = 9007199254740992.0
    groups[2][0]["source_value_token"] = "9007199254740992.0"
    first = dataset_records(*groups)["dataset:a"].vector("sample:a", pollen_only=True)
    groups[2][0]["source_value_token"] = "9007199254740993.0"
    second = dataset_records(*groups)["dataset:a"].vector("sample:a", pollen_only=True)
    assert first != second
