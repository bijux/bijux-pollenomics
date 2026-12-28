"""Complete query slots preserve sparse reporting without creating cereal facts."""

from __future__ import annotations

from copy import deepcopy
import json
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.inventory import (
    build_inventory,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    CEREAL_OBSERVABILITY,
)


def fixture() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    owner = {
        "site_id": "neotoma:site:1",
        "dataset_id": "neotoma:dataset:1",
        "collection_unit_id": "neotoma:collection-unit:1",
        "country_code": "SE",
    }
    samples = [
        {
            **owner,
            "sample_id": f"neotoma:sample:{i}",
            "source_use_status": "permitted",
            "observation_rows": 1,
            "pollen_candidate_sums_by_exact_unit": '{"NISP": "100"}',
            "terrestrial_denominator_status": "not_admitted",
        }
        for i in (1, 2)
    ]
    observations = [
        {
            **owner,
            "sample_id": sample["sample_id"],
            "observation_id": f"neotoma:observation:{i}",
            "source_taxon_id": native,
            "source_reported_name": name,
            "source_unit": "NISP",
            "source_use_status": "permitted",
            "native_pollen_status": "literal_source_pollen",
            "reader_count_status": "count_candidate",
            "exact_numeric_value": value,
            "exact_integer": value,
            "native_source_locator": "private-source",
        }
        for sample, i, native, name, value in [
            (samples[0], 1, 3926, "Secale cereale", "2"),
            (samples[1], 2, 417, "Poaceae", "100"),
        ]
    ]
    vocabulary = [
        {
            "source_native_id": native,
            "source_reported_name": name,
            "source_unit": "NISP",
            "author_lookup_target": lookup,
            "scientific_admission_allowed": False,
        }
        for native, name, lookup in [
            (3926, "Secale cereale", "Secale"),
            (1947, "Cerealia-type", None),
            (3924, "Hordeum/Secale", None),
            (969, "Triticum", "Cerealia-t"),
        ]
    ]
    counts = {
        "source_use": {"purpose": CEREAL_OBSERVABILITY},
        "samples": samples,
        "observations": observations,
        "denominator_constraints": [{**owner, "metadata_use_status": "permitted"}],
        "counts": {"samples": 2, "observations": 2},
    }
    return counts, vocabulary


def test_full_roster_and_grass_without_cereal_retains_unknown() -> None:
    counts, vocabulary = fixture()
    result = build_inventory(counts, vocabulary, expected_review_rows=1)
    assert result["slot_count"] == 8
    assert result["review_audit"]["explicit_zeros"] == 0
    rows = {
        r["native_taxon_id"]: r
        for r in result["rows"]
        if r["sample_id"] == "neotoma:sample:2"
    }
    assert set(rows) == {3926, 1947, 3924, 969}
    assert rows[3926]["native_status"] == "unreported"
    assert rows[3926]["native_value"] is None
    assert json.loads(rows[3926]["observed_panel_sums_json"]) == {"NISP": "100"}
    assert rows[3926]["independent_trials"] is None
    assert rows[3926]["detection_probability"] is None
    assert rows[3926]["age_use_status"].startswith("unavailable")
    assert all("no_scientific" in r["identification_status"] for r in rows.values())


def test_original_cell_preserves_sparse_native_status() -> None:
    counts, vocabulary = fixture()
    original = [
        {
            "sample_id": "neotoma:sample:2",
            "dataset_id": "neotoma:dataset:1",
            "native_taxon_id": 3926,
            "original_value": 0,
            "native_value": None,
            "original_status": "explicit_zero",
            "original_row_index": 2,
        }
    ]
    row = next(
        r
        for r in build_inventory(counts, vocabulary, original_rows=original)["rows"]
        if r["sample_id"] == "neotoma:sample:2" and r["native_taxon_id"] == 3926
    )
    assert (row["native_status"], row["native_value"]) == ("unreported", None)
    assert (row["reporting_status"], row["reported_value"]) == ("recorded_zero", "0")
    counts["samples"][1]["source_use_status"] = "blocked"
    row = next(
        r
        for r in build_inventory(counts, vocabulary, original_rows=original)["rows"]
        if r["sample_id"] == "neotoma:sample:2" and r["native_taxon_id"] == 3926
    )
    assert row["reporting_status"] == "unavailable"
    assert row["original_status"] is None
    assert row["native_source_locators_json"] is None


def test_removing_explicit_zero_creates_unknown_not_absence() -> None:
    counts, vocabulary = fixture()
    counts["observations"][0].update(exact_numeric_value="0", exact_integer="0")
    before = build_inventory(counts, vocabulary)["rows"][0:]
    assert any(r["native_status"] == "recorded_zero" for r in before)
    counts["observations"].pop(0)
    counts["samples"][0]["observation_rows"] = 0
    counts["counts"]["observations"] -= 1
    after = build_inventory(counts, vocabulary)["rows"]
    assert not any(r["native_status"] == "recorded_zero" for r in after)
    assert all(
        r["native_status"] == "unavailable"
        for r in after
        if r["sample_id"] == "neotoma:sample:1"
    )


@pytest.mark.parametrize(
    "change",
    [
        "sample",
        "observation",
        "owner",
        "omission",
        "constraint",
        "promotion",
        "purpose",
        "audit",
    ],
)
def test_roster_or_scope_change_refuses(change: str) -> None:
    counts, vocabulary = fixture()
    if change == "sample":
        counts["samples"].append(deepcopy(counts["samples"][0]))
    elif change == "observation":
        counts["observations"][1]["observation_id"] = counts["observations"][0][
            "observation_id"
        ]
    elif change == "owner":
        counts["observations"][0]["site_id"] = "neotoma:site:2"
    elif change == "omission":
        counts["observations"].pop()
        counts["counts"]["observations"] -= 1
    elif change == "constraint":
        counts["denominator_constraints"].clear()
    elif change == "promotion":
        vocabulary[0]["scientific_admission_allowed"] = True
    elif change == "purpose":
        counts["source_use"]["purpose"] = "other"
    with pytest.raises(ValueError):
        build_inventory(
            counts, vocabulary, expected_review_rows=2 if change == "audit" else None
        )


@pytest.mark.parametrize(
    "field,value,expected",
    [
        ("reader_count_status", "refused", "unavailable"),
        ("source_unit", "percent", "ambiguous"),
        ("source_reported_name", "Secale", "ambiguous"),
        ("native_pollen_status", "not_literal_source_pollen", "unavailable"),
        ("exact_numeric_value", True, "unavailable"),
    ],
)
def test_actual_count_reader_and_literal_qualification_survive(
    field: str, value: Any, expected: str
) -> None:
    counts, vocabulary = fixture()
    counts["observations"][0][field] = value
    row = next(
        r
        for r in build_inventory(counts, vocabulary)["rows"]
        if r["sample_id"] == "neotoma:sample:1" and r["native_taxon_id"] == 3926
    )
    assert row["native_status"] == expected
    assert row["native_value"] is None
