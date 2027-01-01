"""A collection summary and stage matrix must describe one owner population."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.contracts.families.reconciliation import (
    validate_shared_source_family_rows,
)


def _row() -> dict[str, object]:
    return {
        "source_key": "raa",
        "raw_status": "present",
        "normalized_status": "present",
        "reviewed_status": "present",
        "published_status": "missing",
        "authority_status": "review_required",
        "authority_reasons": ["source_review"],
        "coverage_metrics": {"sites": 0},
        "blocking_reasons": ["source_review"],
    }


def test_shared_population_allows_stage_only_context() -> None:
    summary = {"source_family_state_rows": [_row()]}
    matrix = {
        "row_count": 1,
        "rows": [{**_row(), "source_context_profile": {"status": "qualified"}}],
    }
    validate_shared_source_family_rows(summary, matrix)


@pytest.mark.parametrize(
    "change", ["metric", "owner", "duplicate", "missing", "count", "boolean"]
)
def test_shared_population_rejects_mixed_generations(change: str) -> None:
    summary = {"source_family_state_rows": [_row()]}
    matrix = {"row_count": 1, "rows": [deepcopy(_row())]}
    row = matrix["rows"][0]
    if change == "metric":
        row["coverage_metrics"] = {"sites": 1}
    elif change == "owner":
        row["source_key"] = "other"
    elif change == "duplicate":
        matrix["rows"].append(deepcopy(row))
        matrix["row_count"] = 2
    elif change == "missing":
        row.pop("authority_status")
    elif change == "count":
        matrix["row_count"] = 2
    else:
        row["coverage_metrics"] = {"sites": False}
    with pytest.raises(ValueError, match="Source-family"):
        validate_shared_source_family_rows(summary, matrix)
