"""Source sample shares keep native and selected-panel denominators distinct."""

from copy import deepcopy
import hashlib
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    SOURCES,
    _pinned_bytes,
    read_contributions,
    summarize_contributions,
)


def account() -> dict[str, Any]:
    samples = []
    for sample_id, pollen, age, young, old in (
        (11, 100, 2800, None, None),
        (12, 200, 3000, 2600, 3300),
    ):
        samples.append(
            {
                "sample_id": sample_id,
                "pollen_N": pollen,
                "pollen_denominator_status": "complete_literal_reported_rows",
                "native_ages": [
                    {
                        "chronologyid": 38422,
                        "age": age,
                        "ageyounger": young,
                        "ageolder": old,
                    }
                ],
            }
        )
    return {
        "chronology_id": 38422,
        "window": [2700, 3200],
        "unassignable_age_sample_ids": [],
        "samples": samples,
        "selected_sample_ids": [11, 12],
        "window_native_pollen_N": 300,
        "taxon_axis": [
            {
                "native_label": "Betula",
                "cells": [
                    {"sample_id": 11, "state": "reported_positive", "count": 10},
                    {"sample_id": 12, "state": "reported_positive", "count": 30},
                ],
            },
            {
                "native_label": "Ulmus",
                "cells": [
                    {"sample_id": 11, "state": "reported_positive", "count": 5},
                    {"sample_id": 12, "state": "reported_positive", "count": 5},
                ],
            },
        ],
    }


def test_shares_flags_and_age_bounds_follow_native_owners() -> None:
    result = summarize_contributions(account())
    assert result["full_pollen_N"] == 300
    assert result["panel_N"] == 50
    first, second = result["samples"]
    assert first["pollen_share"] == pytest.approx(1 / 3)
    assert second["panel_share"] == pytest.approx(35 / 50)
    assert not first["panel_count_at_least_twice_smallest"]
    assert second["panel_count_at_least_twice_smallest"]
    assert first["age_bounds_status"] == "not_reported"
    assert second["age_bounds_status"] == "crosses_window"


def test_missing_panel_is_not_zero_or_admitted_to_pooled_panel() -> None:
    value = account()
    cell = value["taxon_axis"][1]["cells"][1]
    cell.update(
        state="omitted_known_dataset_taxon_conditional_nondetection", count=None
    )
    result = summarize_contributions(value)
    assert result["panel_N"] is None
    assert result["samples"][1]["panel_N"] is None
    assert all(row["panel_share"] is None for row in result["samples"])
    assert result["samples"][1]["panel_counts"]["Ulmus"] is None


@pytest.mark.parametrize("mutation", ["duplicate", "unknown_age", "total"])
def test_inconsistent_support_is_refused(mutation: str) -> None:
    value = deepcopy(account())
    if mutation == "duplicate":
        value["samples"][1]["sample_id"] = 11
    elif mutation == "unknown_age":
        value["unassignable_age_sample_ids"] = [99]
    else:
        value["window_native_pollen_N"] = 301
    with pytest.raises(ValueError):
        summarize_contributions(value)


def test_pinned_source_reads_exact_bytes_and_refuses_changes(tmp_path: Path) -> None:
    source = tmp_path / "source.json"
    source.write_bytes(b"original")
    digest = hashlib.sha256(b"original").hexdigest()
    assert _pinned_bytes(source, 8, digest) == b"original"
    source.write_bytes(b"modified")
    with pytest.raises(ValueError, match="identity differs"):
        _pinned_bytes(source, 8, digest)
    source.write_bytes(b"original-extra")
    with pytest.raises(ValueError, match="identity differs"):
        _pinned_bytes(source, 8, digest)


def test_panel_cannot_exceed_reported_full_pollen() -> None:
    value = account()
    value["taxon_axis"][0]["cells"][0]["count"] = 101
    with pytest.raises(ValueError, match="exceeds"):
        summarize_contributions(value)


def _public_repository() -> Path:
    location = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if location is None:
        pytest.skip("public source checkout was not selected")
    return Path(location)


def test_actual_public_source_reader_preserves_native_denominators() -> None:
    result = read_contributions(_public_repository())
    boke, krag = result["sites"]["BOKE"], result["sites"]["KRAG"]
    assert (boke["full_pollen_N"], boke["panel_N"]) == (2553, 675)
    assert (krag["full_pollen_N"], krag["panel_N"]) == (3973, 542)
    assert [row["sample_id"] for row in boke["samples"]] == [552419, 552422, 552421]
    assert [row["sample_id"] for row in krag["samples"]] == [
        233252,
        233253,
        233254,
        233255,
    ]
    assert [
        row["sample_id"]
        for row in boke["samples"]
        if row["panel_count_at_least_twice_smallest"]
    ] == [552421]
    assert all(row["age_bounds_status"] == "not_reported" for row in boke["samples"])
    assert all(row["age_bounds_status"] == "crosses_window" for row in krag["samples"])


def test_actual_public_reader_refuses_wrong_source_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = _public_repository()
    name, size, _, dataset, unit, chronology = SOURCES["BOKE"]
    monkeypatch.setitem(
        SOURCES, "BOKE", (name, size, "0" * 64, dataset, unit, chronology)
    )
    with pytest.raises(ValueError, match="Source identity differs"):
        read_contributions(repository)
