"""Reference witnesses must match exact native owners, ordinals, values and models."""

from __future__ import annotations

from copy import deepcopy
import csv
from hashlib import sha256
import io
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.endpoints import (
    review_endpoints,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.historical_reference import (
    MEMBERS,
    compare_reference,
    read_reference,
)

from .test_endpoints import claim, frame


def fixture() -> tuple[dict[str, Any], dict[str, Any], dict[str, list[dict[str, str]]]]:
    raw = frame()
    for row in raw["observations"]:
        row["native_source_locator"] = '{"datum":0,"part":"part-001.json"}'
    ages = {
        sample["sample_id"]: [claim(sample, age)]
        for sample, age in zip(raw["samples"][:3], (170, 150, 30), strict=True)
    }
    result = review_endpoints(raw, raw["observations"], ages, {})
    reference = {
        "samples": [
            {
                "sample": str(i),
                "site": "1" if i < 4 else "2",
                "unit": "1" if i < 4 else "2",
                "dataset": "1" if i < 4 else "2",
                "population": "SE" if i < 4 else "unresolved",
            }
            for i in range(1, 5)
        ],
        "cereal-rows": [
            {
                "sample": "1",
                "datum_ordinal_1": "1",
                "native_id": "3926",
                "label": "Secale cereale",
                "lookup": "Secale",
                "nisp": "2",
                "part": "1",
            },
            {
                "sample": "3",
                "datum_ordinal_1": "1",
                "native_id": "3926",
                "label": "Secale cereale",
                "lookup": "Secale",
                "nisp": "0",
                "part": "1",
            },
        ],
        "age-claims": [
            {
                "sample": str(i),
                "chronologyid": "9",
                "agetype": "Calibrated radiocarbon years BP",
                "age": str(age),
                "ageolder": "",
                "ageyounger": "",
            }
            for i, age in ((1, 170), (2, 150), (3, 30))
        ]
        + [
            {
                "sample": "4",
                "chronologyid": "",
                "agetype": "",
                "age": "",
                "ageolder": "",
                "ageyounger": "",
            }
        ],
        "profile-windows": [
            {
                "dataset": "1",
                "chronology": "9",
                "window": str(i),
                "sample_ids": "3" if i == 0 else "1 2" if i == 1 else "",
                "direct_nisp": "2" if i == 1 else "0",
            }
            for i in range(25)
        ],
        "pairs": [
            {
                "dataset": "1",
                "chronology": "9",
                "site": "1",
                "pattern": "older only",
                "older_witnesses": "1",
                "younger_witnesses": "",
            }
        ],
    }
    return raw, result, reference


def test_independent_reference_frame_preserves_empty_windows_and_unreported_age() -> (
    None
):
    raw, result, reference = fixture()
    compared = compare_reference(raw, result, reference)
    assert compared["samples"] == 4
    assert compared["age_occurrences_including_unreported_placeholders"] == 4
    assert compared["profile_windows"] == 25
    assert compared["same_profile_pairs"] == 1


@pytest.mark.parametrize(
    "surface,field,value",
    [
        ("cereal-rows", "nisp", "3"),
        ("cereal-rows", "datum_ordinal_1", "2"),
        ("samples", "unit", "2"),
        ("pairs", "younger_witnesses", "3"),
        ("age-claims", "chronologyid", "10"),
    ],
)
def test_reference_drift_cannot_be_hidden_by_equal_aggregate_counts(
    surface: str, field: str, value: str
) -> None:
    raw, result, reference = fixture()
    changed = deepcopy(reference)
    changed[surface][0][field] = value
    with pytest.raises(ValueError, match="differs|differ"):
        compare_reference(raw, result, changed)


def test_archive_requires_independent_pin_and_every_selected_checksum(
    tmp_path: Path,
) -> None:
    _, _, reference = fixture()
    files = {}
    for name in MEMBERS:
        rows = reference[name]
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        files[f"evidence/{name}.csv"] = stream.getvalue().encode("utf-8-sig")
    sums = (
        "\n".join(
            sha256(value).hexdigest() + "  " + name for name, value in files.items()
        )
        + "\n"
    )
    path = tmp_path / "historical.zip"
    with ZipFile(path, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)
        archive.writestr("SHA256SUMS", sums)
        archive.writestr(
            "issues/ignored-control.txt",
            "This non-scientific member must not be returned.",
        )
    captured, raw = read_reference(path, sha256(path.read_bytes()).hexdigest())
    assert set(captured) == set(MEMBERS)
    assert raw == path.read_bytes()
    with pytest.raises(ValueError, match="pin"):
        read_reference(path, "0" * 64)
    with ZipFile(path, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value + b"changed")
        archive.writestr("SHA256SUMS", sums)
    with pytest.raises(ValueError, match="checksum"):
        read_reference(path, sha256(path.read_bytes()).hexdigest())
