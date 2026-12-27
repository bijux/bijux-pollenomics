"""Preserve actual source ownership and unassessed laboratory evidence."""

from hashlib import sha256
import json
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_laboratory import (
    inventory as inventory_owner,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_laboratory.inventory import (
    build_inventory,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    LABORATORY_EVIDENCE,
)


def product() -> dict[str, Any]:
    owner = {
        "dataset_id": "neotoma:dataset:1",
        "site_id": "neotoma:site:2",
        "collection_unit_id": "neotoma:collection-unit:3",
        "country_code": "SE",
    }
    person = {
        "sampleanalyst": {
            "present": True,
            "value": [{"contactid": {"present": True, "value": 9}}],
        }
    }
    return {
        "source_use": {"purpose": LABORATORY_EVIDENCE},
        "counts": {"datasets": 1, "samples": 1, "observations": 1},
        "denominator_constraints": [
            {
                **owner,
                "metadata_use_status": "permitted",
                "source_notes": "A method note; criteria not assessed.",
            }
        ],
        "samples": [
            {
                **owner,
                "sample_id": "neotoma:sample:4",
                "source_use_status": "permitted",
                "source_sample_support": json.dumps(person),
            }
        ],
        "observations": [
            {
                **owner,
                "sample_id": "neotoma:sample:4",
                "observation_id": "neotoma:observation:5",
                "source_use_status": "permitted",
                "reader_count_status": "count_candidate",
                "native_pollen_status": "literal_source_pollen",
                "source_taxon_id": 10,
                "source_reported_name": "source rye",
                "source_unit": "NISP",
                "numeric_status": "nonnegative_integer",
                "exact_integer": "1",
            }
        ],
    }


TARGETS = {(10, "source rye", "NISP"): "Secale"}


def test_source_lead_and_analyst_do_not_establish_lab_or_chronology() -> None:
    result = build_inventory(product(), TARGETS)
    sample = result["samples"][0]
    assert sample["analyst_status"] == "reported_source_analyst"
    assert (
        sample["source_analyst_digest"]
        and "not_a_laboratory" in sample["analyst_interpretation"]
    )
    assert all(
        value == "unestablished_in_assessed_projection"
        for value in result["datasets"][0]["laboratory_evidence"].values()
    )
    lead = result["single_grain_source_leads"][0]
    assert lead["observation_id"] == "neotoma:observation:5"
    assert (
        lead["chronology_comparison"]
        == "withheld_no_chronology_authority_in_this_transaction"
    )
    assert lead["identification_comparison"].startswith("withheld_")


def test_absence_denial_and_foreign_owner_are_not_invented() -> None:
    value = product()
    value["samples"][0]["source_sample_support"] = json.dumps(
        {"sampleanalyst": {"present": False, "value": None}}
    )
    assert build_inventory(value, TARGETS)["samples"][0]["analyst_status"] == "omitted"
    value = product()
    value["denominator_constraints"][0]["metadata_use_status"] = "unresolved"
    value["denominator_constraints"][0]["source_notes"] = None
    with pytest.raises(ValueError, match="metadata authority"):
        build_inventory(value, TARGETS)
    value["samples"][0]["source_sample_support"] = None
    assert (
        build_inventory(value, TARGETS)["samples"][0]["analyst_status"]
        == "source_use_unresolved"
    )
    value = product()
    value["observations"][0]["dataset_id"] = "neotoma:dataset:99"
    with pytest.raises(ValueError, match="sample owner"):
        build_inventory(value, TARGETS)
    value = product()
    value["samples"][0]["source_use_status"] = "blocked"
    with pytest.raises(ValueError, match="source use differs"):
        build_inventory(value, TARGETS)
    value = product()
    value["source_use"]["purpose"] = "swedish-counting-protocol-review"
    with pytest.raises(ValueError, match="own source-use purpose"):
        build_inventory(value, TARGETS)


def test_one_row_never_promotes_mixed_spore_or_unmapped_label() -> None:
    value = product()
    value["observations"][0]["native_pollen_status"] = "not_literal_source_pollen"
    assert not build_inventory(value, TARGETS)["single_grain_source_leads"]
    value = product()
    value["observations"][0]["source_reported_name"] = "source rye-like"
    assert not build_inventory(value, TARGETS)["single_grain_source_leads"]
    value = product()
    value["observations"][0]["exact_integer"] = "0"
    assert not build_inventory(value, TARGETS)["single_grain_source_leads"]


def test_preparation_is_bound_to_exact_owner_and_note(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = product()
    note = value["denominator_constraints"][0]["source_notes"]
    monkeypatch.setattr(
        inventory_owner,
        "PREPARATION_NOTES",
        {"neotoma:dataset:1": sha256(note.encode()).hexdigest()},
    )
    row = build_inventory(value, TARGETS)["datasets"][0]
    assert row["laboratory_evidence"]["preparation"] == "source_reported_unverified"
    assert (
        row["source_preparation"]["scope"]
        == "source_reported_not_independent_validation"
    )
    value["denominator_constraints"][0]["source_notes"] += " changed"
    assert build_inventory(value, TARGETS)["datasets"][0]["source_preparation"] is None
    value = product()
    for row in (
        value["denominator_constraints"][0],
        value["samples"][0],
        value["observations"][0],
    ):
        row["dataset_id"] = "neotoma:dataset:2"
    assert build_inventory(value, TARGETS)["datasets"][0]["source_preparation"] is None
    value["denominator_constraints"][0]["source_notes"] = None
    assert build_inventory(value, TARGETS)["datasets"][0]["source_preparation"] is None
