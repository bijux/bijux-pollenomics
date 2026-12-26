from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.svar_population.screening import (
    compare_screening,
)


def _fixture() -> tuple[list[list[Any]], list[dict[str, Any]], dict[str, Any]]:
    historic = [[0, "one", True], [1, "two", False], [2, "three", True]]
    selected = [{"lake_id": "one"}, {"lake_id": "three"}]
    account = {
        "source_lake_count": 3,
        "screening_eligible_lake_count": 2,
        "screening_excluded_lake_count": 1,
        "screening_exclusion_reason_counts": {"name_empty": 1},
        "screening_exclusions": [
            {
                "source_feature_index": 1,
                "source_fields": {"sjoid": "two"},
                "reason_code": "name_empty",
            }
        ],
    }
    return historic, selected, account


def test_matching_occurrences_return_only_aggregate_evidence() -> None:
    historic, selected, account = _fixture()
    result = compare_screening(historic, selected, account)
    assert result == {
        "source_feature_count": 3,
        "screened_feature_count": 2,
        "excluded_feature_count": 1,
        "exclusion_reasons": {"name_empty": 1},
        "selected_occurrences_match": True,
        "excluded_occurrences_match": True,
    }
    assert "one" not in str(result) and "two" not in str(result)


@pytest.mark.parametrize(
    "damage",
    [
        "equal_count_substitution",
        "excluded_owner",
        "historical_substitution",
        "order",
        "reason",
    ],
)
def test_refuses_identity_or_partition_changes(damage: str) -> None:
    historic, selected, account = deepcopy(_fixture())
    if damage == "equal_count_substitution":
        selected[1]["lake_id"] = "one"
    elif damage == "excluded_owner":
        account["screening_exclusions"][0]["source_fields"]["sjoid"] = "other"
    elif damage == "historical_substitution":
        historic[2][1] = "one"
    elif damage == "order":
        selected.reverse()
    else:
        account["screening_exclusion_reason_counts"] = {"name_empty": 2}
    with pytest.raises(ValueError):
        compare_screening(historic, selected, account)
