"""A controlled analyst and reporting transition cannot create a rye onset."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_laboratory.controls import (
    synthetic_protocol_transition,
)


def samples() -> tuple[dict[str, Any], dict[str, Any]]:
    owner = {
        "source_scope": "synthetic_control",
        "dataset_id": "d",
        "site_id": "s",
        "collection_unit_id": "u",
        "chronology_id": "c",
    }
    first = {
        **owner,
        "sample_id": "one",
        "analyst": "analyst-a",
        "documented_vocabulary": "broad_cereal_only",
        "coarse_cereal": 1,
        "separate_rye": None,
    }
    second = {
        **owner,
        "sample_id": "two",
        "analyst": "analyst-b",
        "documented_vocabulary": "broad_cereal_and_separate_rye",
        "coarse_cereal": 1,
        "separate_rye": 1,
    }
    return first, second


def test_synthetic_analyst_schema_switch_is_not_a_proven_ecological_onset() -> None:
    first, second = samples()
    result = synthetic_protocol_transition(first, second)
    assert result["assessment"] == "measurement_break_warning"
    assert result["source_analyst_change"] == "reported"
    assert result["coarse_cereal"] == [1, 1]
    assert result["separate_rye"] == [None, 1]
    assert result["preservation"].startswith("unestablished")
    collapse = synthetic_protocol_transition(second, first)
    assert collapse["assessment"] == "measurement_break_warning"
    assert collapse["separate_rye"] == [1, None]
    second["documented_vocabulary"] = None
    assert (
        synthetic_protocol_transition(first, second)["assessment"]
        == "withheld_vocabulary_not_documented"
    )


def test_foreign_chronology_alias_and_negative_counts_refuse() -> None:
    first, second = samples()
    unsupported = deepcopy(second)
    unsupported["source_scope"] = "historical"
    with pytest.raises(ValueError, match="does not assess historical"):
        synthetic_protocol_transition(first, unsupported)
    for field in ("dataset_id", "site_id", "collection_unit_id", "chronology_id"):
        other = deepcopy(second)
        other[field] = "different"
        with pytest.raises(ValueError, match="one source and chronology"):
            synthetic_protocol_transition(first, other)
    second["coarse_cereal"] = -1
    with pytest.raises(ValueError, match="nonnegative integer"):
        synthetic_protocol_transition(first, second)
