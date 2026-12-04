"""Inspect source-element mass without changing source accounting admission."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.materialization.neotoma.accounting import (
    source_accounting,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.candidate_mass import (
    assess_neotoma_candidate_count_mass,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.element_mass import (
    inspect_sample_element_mass,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    assess_neotoma_pollen_screen,
)
from bijux_pollenomics.analysis.lra.materialization.reading import read_neotoma_evidence

from ...support import authorities


@pytest.fixture
def owned_sample(tmp_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    screen = assess_neotoma_pollen_screen(evidence).as_dict()
    owner = assess_neotoma_candidate_count_mass(evidence, screen)
    sample = owner["sample_rows"][0]
    accounting = source_accounting(evidence, [sample["sample_id"]])
    records = [
        accounting.observation(row)
        for row in evidence.rows("observations")
        if row.payload()["sample_id"] == sample["sample_id"]
    ]
    return sample, records


def test_actual_accounting_and_mass_owner_reconcile(
    owned_sample: tuple[dict[str, Any], list[dict[str, Any]]],
) -> None:
    sample, records = owned_sample
    result = inspect_sample_element_mass(sample, records)
    assert result["sample_id"] == sample["sample_id"]
    assert result["candidate_observations"] == 2
    assert result["refused_observations"] == 3
    assert result["partitions"][0]["source_unit"] == "NISP"
    assert result["partitions"][0]["source_element"] == "pollen"
    assert result["partitions"][0]["exact_sum"] == 9007199254740993
    assert result["partitions"][0]["observed_zeros"] == 1
    assert "refused_observations" in result["hold_reasons"]
    assert result["pollen_denominator_status"] == "not_admitted"
    assert result["lra_admission_status"] == "refused"
    assert len(result["refusals"]) == 3
    assert {
        row["source_observation"]["detection_status"] for row in result["refusals"]
    } == {"source_null", "not_provided_by_source", "reported_value"}


@pytest.mark.parametrize(
    "drift",
    [
        "count",
        "sample",
        "country",
        "duplicate_locator",
        "mass",
        "status",
        "candidate_reason",
    ],
)
def test_rejects_unmatched_or_inconsistent_input(
    owned_sample: tuple[dict[str, Any], list[dict[str, Any]]], drift: str
) -> None:
    sample, records = deepcopy(owned_sample)
    if drift == "count":
        records.pop()
    elif drift == "sample":
        records[0]["source_observation"]["sample_id"] = "different"
    elif drift == "country":
        records[0]["source_observation"]["country_code"] = "different"
    elif drift == "duplicate_locator":
        records[1]["source_locator"] = records[0]["source_locator"]
    elif drift == "mass":
        sample["source_unit_partitions"][0]["pollen_exact_count_sum"] += 1
    elif drift == "status":
        records[0]["selected"] = False
    else:
        next(row for row in records if row["count_status"] == "count_candidate")[
            "count_reason_codes"
        ] = ["missing_parent_site_id"]
    with pytest.raises(ValueError):
        inspect_sample_element_mass(sample, records)


def test_holds_duplicates_mixed_units_and_missing_label_without_losing_mass(
    owned_sample: tuple[dict[str, Any], list[dict[str, Any]]],
) -> None:
    from collections import Counter

    from bijux_pollenomics.analysis.lra.materialization.neotoma.candidate_mass import (
        _add,
        _totals,
        _units,
    )

    sample, original = deepcopy(owned_sample)
    source = next(row for row in original if row["count_status"] == "count_candidate")
    records = []
    for index, (value, unit, element) in enumerate(
        [
            (2, "NISP", "pollen"),
            (3, "NISP", "pollen"),
            (4, "number", "spore"),
            (0, "NISP", None),
        ]
    ):
        row = deepcopy(source)
        row["source_locator"]["row_index"] = index + 1000
        obs = row["source_observation"]
        obs["observation_id"] = f"observation-{index}"
        obs["variable_id"] = "same" if index < 2 else f"variable-{index}"
        obs["source_unit"], obs["source_value"] = unit, value
        obs["source_payload"]["units"] = unit
        obs["source_payload"]["value"] = value
        obs["source_element"], obs["source_element_type"] = element, element
        row["typed_count"] = value
        records.append(row)
    counts: Counter[str] = Counter()
    units: dict[str, Counter[str]] = {}
    for row in records:
        _add(counts, units, row)
    sample.update(_totals(counts), source_unit_partitions=_units(units))
    result = inspect_sample_element_mass(sample, records)
    assert result["hold_reasons"] == [
        "duplicate_variable_unit_groups",
        "mixed_exact_count_units",
        "unresolved_source_element_labels",
    ]
    assert result["duplicate_variable_unit_groups"] == [
        {
            "variable_id": "same",
            "source_unit": "NISP",
            "observation_ids": ["observation-0", "observation-1"],
        }
    ]
    parts = {
        (row["source_unit"], row["source_element"]): row for row in result["partitions"]
    }
    assert parts["NISP", "pollen"]["exact_sum"] == 5
    assert parts["number", "spore"]["exact_sum"] == 4
    assert parts["NISP", None]["observed_zeros"] == 1


@pytest.mark.parametrize(
    "forgery",
    ["typed_count", "source_value", "payload_value", "missing_unit", "unknown_unit"],
)
def test_caller_coherent_mass_rejects_inconsistent_count_or_unit(
    owned_sample: tuple[dict[str, Any], list[dict[str, Any]]], forgery: str
) -> None:
    from collections import Counter

    from bijux_pollenomics.analysis.lra.materialization.neotoma.candidate_mass import (
        _add,
        _totals,
        _units,
    )

    sample, records = deepcopy(owned_sample)
    record = next(row for row in records if row["count_status"] == "count_candidate")
    obs = record["source_observation"]
    if forgery == "typed_count":
        record["typed_count"] += 3
    elif forgery == "source_value":
        obs["source_value"] = 999
    elif forgery == "payload_value":
        obs["source_payload"]["value"] = 999
    elif forgery == "missing_unit":
        obs["source_unit"] = None
    else:
        obs["source_unit"] = obs["source_payload"]["units"] = "unknown-unit"
        obs["unit_family"] = "unresolved"
    counts: Counter[str] = Counter()
    units: dict[str, Counter[str]] = {}
    for row in records:
        _add(counts, units, row)
    sample.update(_totals(counts), source_unit_partitions=_units(units))
    with pytest.raises(ValueError, match="count|unit"):
        inspect_sample_element_mass(sample, records)


def test_unknown_unit_refusal_is_preserved_and_held(
    owned_sample: tuple[dict[str, Any], list[dict[str, Any]]],
) -> None:
    sample, records = deepcopy(owned_sample)
    record = next(row for row in records if row["count_status"] == "refused")
    obs = record["source_observation"]
    obs["source_unit"] = obs["source_payload"]["units"] = None
    obs["unit_family"] = "unresolved"
    result = inspect_sample_element_mass(sample, records)
    assert "unsupported_source_unit" in result["hold_reasons"]
    assert any(
        row["observation_id"] == obs["observation_id"] for row in result["refusals"]
    )
