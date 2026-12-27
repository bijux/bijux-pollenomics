"""Keep absent requests and country ownership distinct from zero outcomes."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.eligibility import (
    inventory_unassessed_windows,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    TEMPORAL_POOLING,
)


def test_source_ledger_does_not_admit_or_zero_fill() -> None:
    counts: dict[str, Any] = {
        "source_snapshot_id": "retained",
        "source_use": {"purpose": TEMPORAL_POOLING, "permitted": ["d1"], "blocked": []},
        "samples": [
            {
                "sample_id": "s1",
                "dataset_id": "d1",
                "site_id": "site",
                "country_code": "SE",
            },
            {
                "sample_id": "s2",
                "dataset_id": "d1",
                "site_id": "other",
                "country_code": "UNASSIGNED",
            },
        ],
    }
    ages = {"authorities": {"d1": {"purpose": TEMPORAL_POOLING}}, "refusals": {}}
    result = inventory_unassessed_windows(counts, ages)
    assert (
        result["registered_sweden_samples"],
        result["other_or_unassigned_samples"],
    ) == (1, 1)
    assert len(result["windows"]) == 25
    assert all(row["numeric_result"] is None for row in result["windows"])
    duplicate = deepcopy(counts)
    duplicate["samples"].append(deepcopy(duplicate["samples"][0]))
    with pytest.raises(ValueError, match="duplicate"):
        inventory_unassessed_windows(duplicate, ages)
    wrong = deepcopy(counts)
    wrong["source_use"]["purpose"] = "unrelated"
    with pytest.raises(ValueError, match="own source-use"):
        inventory_unassessed_windows(wrong, ages)


def test_count_refusal_and_chronology_grant_remain_separate() -> None:
    counts: dict[str, Any] = {
        "source_snapshot_id": "retained",
        "source_use": {"purpose": TEMPORAL_POOLING, "permitted": [], "blocked": ["d1"]},
        "samples": [
            {
                "sample_id": "s1",
                "dataset_id": "d1",
                "site_id": "site",
                "country_code": "SE",
            }
        ],
    }
    ages = {"authorities": {"d1": {"purpose": TEMPORAL_POOLING}}, "refusals": {}}
    result = inventory_unassessed_windows(counts, ages)
    assert result["windows"][0]["count_authority_refused_datasets"] == ["d1"]
    assert result["windows"][0]["chronology_authority_refused_datasets"] == []
    assert result["windows"][0]["numeric_result"] is None
