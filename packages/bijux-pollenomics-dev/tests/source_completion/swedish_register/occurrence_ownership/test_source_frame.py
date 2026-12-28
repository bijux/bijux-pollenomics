"""Keep source declarations independent of emitted register membership."""

from copy import deepcopy
from hashlib import sha256
import json
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.source_frame import (
    declare_source_frame,
)


def manifest() -> dict[str, Any]:
    return {
        "source": "Neotoma",
        "datasettype": "pollen",
        "requested_dataset_count": 3,
        "requested_dataset_ids": [11, 12, 13],
        "downloaded_dataset_count": 2,
        "downloaded_dataset_ids": [11, 13],
        "row_count": 2,
        "part_count": 1,
        "parts": [
            {
                "filename": "part-001.json",
                "part_number": 1,
                "row_count": 2,
                "downloaded_dataset_count": 2,
                "downloaded_dataset_ids": [11, 13],
            }
        ],
    }


def declare(value: dict[str, Any]) -> Any:
    raw = json.dumps(value).encode()
    return declare_source_frame(raw, sha256(raw).hexdigest())


def test_complete_declared_frame_preserves_unavailable_dataset() -> None:
    frame = declare(manifest())
    assert [(x.dataset_id, x.capture_status) for x in frame.occurrences] == [
        (11, "captured"),
        (12, "unavailable"),
        (13, "captured"),
    ]


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("requested_dataset_ids", [11, 11, 13]),
        ("requested_dataset_ids", [11, True, 13]),
        ("requested_dataset_ids", [11, 12, 0]),
        ("downloaded_dataset_ids", [11, 99]),
        ("requested_dataset_count", True),
        ("row_count", 3),
        ("part_count", 2),
        ("source", "other"),
    ],
)
def test_invalid_or_miscounted_roster_refuses(field: str, bad: object) -> None:
    value = manifest()
    value[field] = bad
    with pytest.raises(ValueError):
        declare(value)


def test_duplicate_or_omitted_part_identity_refuses() -> None:
    value = manifest()
    value["parts"][0]["downloaded_dataset_ids"] = [11, 11]
    with pytest.raises(ValueError):
        declare(value)
    value = manifest()
    value["parts"][0]["downloaded_dataset_ids"] = [11, 12]
    with pytest.raises(ValueError):
        declare(value)


def test_manifest_digest_duplicate_keys_and_wrong_type_refuse() -> None:
    raw = json.dumps(manifest()).encode()
    with pytest.raises(ValueError, match="trusted identity"):
        declare_source_frame(raw, "0" * 64)
    duplicate = b'{"source":"Neotoma","source":"Neotoma"}'
    with pytest.raises(ValueError, match="Duplicate"):
        declare_source_frame(duplicate, sha256(duplicate).hexdigest())
    value = deepcopy(manifest())
    value["parts"][0]["part_number"] = True
    with pytest.raises(ValueError):
        declare(value)
