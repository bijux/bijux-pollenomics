"""Bounded query versions compare actual native identifiers and ownership."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.query_delta import (
    compare,
    write_delta,
)


def response(rows: Any) -> Any:
    return {
        "status": "success",
        "data": [
            {
                "site": {
                    "siteid": site,
                    "collectionunitid": unit,
                    "datasets": [{"datasetid": dataset}],
                }
            }
            for site, unit, dataset in rows
        ],
    }


def test_equal_total_site_replacement_changes_membership_digest() -> None:
    before = response([(1, 10, 100), (2, 20, 200)])
    after = response([(1, 10, 100), (3, 30, 300)])
    result = compare(before, after)
    assert result["sites"]["before_count"] == result["sites"]["after_count"] == 2
    assert result["sites"]["added"] == [3] and result["sites"]["withdrawn"] == [2]
    assert (
        result["sites"]["before_membership_sha256"]
        != result["sites"]["after_membership_sha256"]
    )
    assert "sample_membership" in result["not_assessed"]


def test_same_count_dataset_owner_swap_is_reported() -> None:
    before = response([(1, 10, 100), (2, 20, 200)])
    after = response([(1, 10, 200), (2, 20, 100)])
    result = compare(before, after)
    assert result["datasets"]["before_count"] == result["datasets"]["after_count"] == 2
    assert result["datasets"]["owner_changes"] == [
        {"id": 100, "before_site_unit": [1, 10], "after_site_unit": [2, 20]},
        {"id": 200, "before_site_unit": [2, 20], "after_site_unit": [1, 10]},
    ]


def test_duplicate_owner_and_limit_are_refused() -> None:
    before = response([(1, 10, 100), (2, 10, 200)])
    with pytest.raises(ValueError, match="collection-unit identity is duplicated"):
        compare(before, response([]))
    with pytest.raises(ValueError, match="truncated"):
        compare(response([(1, 10, 100)] * 500), response([]))


def test_capture_time_and_bytes_are_bound_before_writing(tmp_path: Path) -> None:
    (tmp_path / "artifacts").mkdir()
    before = tmp_path / "before.json"
    after = tmp_path / "after.json"
    before.write_text(json.dumps(response([(1, 10, 100)])))
    after.write_text(json.dumps(response([(1, 10, 100), (2, 20, 200)])))
    first = hashlib.sha256(before.read_bytes()).hexdigest()
    second = hashlib.sha256(after.read_bytes()).hexdigest()
    output = tmp_path / "artifacts/query-delta.json"
    with pytest.raises(ValueError, match="expected identity"):
        write_delta(
            tmp_path,
            before,
            "0" * 64,
            "2026-10-01T00:00:00Z",
            after,
            second,
            "2026-12-24T00:00:00Z",
            output,
        )
    assert not output.exists()
    with pytest.raises(ValueError, match="out of order"):
        write_delta(
            tmp_path,
            before,
            first,
            "2026-12-24T00:00:00Z",
            after,
            second,
            "2026-10-01T00:00:00Z",
            output,
        )
    assert not output.exists()
    write_delta(
        tmp_path,
        before,
        first,
        "2026-10-01T00:00:00Z",
        after,
        second,
        "2026-12-24T00:00:00Z",
        output,
    )
    assert json.loads(output.read_text())["sites"]["added"] == [2]
