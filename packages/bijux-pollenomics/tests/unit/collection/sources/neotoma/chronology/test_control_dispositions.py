"""Every retained chronology control receives a source-scoped disposition."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology.quality import (
    assess_neotoma_chronology_quality,
)

from .quality_source import source


def test_controls_are_reconciled_with_profiles_and_unavailable_models() -> None:
    data = source()
    missing = deepcopy(data["chronology_controls"][0])
    missing.update(
        chronology_control_id="control:missing", chronology_id="model:missing"
    )
    wrong = deepcopy(data["chronology_controls"][0])
    wrong.update(
        chronology_control_id="control:foreign", collection_unit_id="core:foreign"
    )
    data["chronology_controls"].extend([missing, wrong])
    result = assess_neotoma_chronology_quality(**data)
    controls = result["control_diagnostics"]
    assert set(controls) == {
        "control:1",
        "control:2",
        "control:missing",
        "control:foreign",
    }
    assert controls["control:1"]["status"] == "evaluated_in_profiles"
    assert len(controls["control:1"]["profile_ids"]) == 1
    assert controls["control:missing"]["status"] == "chronology_model_unavailable"
    assert controls["control:foreign"]["status"] == "chronology_model_owner_mismatch"


def test_shared_model_retains_every_profile_and_unreferenced_control() -> None:
    data = source()
    second = deepcopy(data["samples"][0])
    second.update(sample_id="sample:other", dataset_id="dataset:other")
    claim = deepcopy(data["age_claims"][0])
    claim.update(
        chronology_claim_id="age:other",
        subject_id="sample:other",
        dataset_id="dataset:other",
    )
    data["samples"].append(second)
    data["age_claims"].append(claim)
    result = assess_neotoma_chronology_quality(**data)
    assert len(result["control_diagnostics"]["control:1"]["profile_ids"]) == 2
    data["samples"].clear()
    result = assess_neotoma_chronology_quality(**data)
    assert (
        result["control_diagnostics"]["control:1"]["status"]
        == "not_referenced_by_sample_profile"
    )
    assert result["control_diagnostics"]["control:1"]["profile_ids"] == []


def test_duplicate_control_identity_is_refused_instead_of_lost() -> None:
    data = source()
    data["chronology_controls"].append(deepcopy(data["chronology_controls"][0]))
    with pytest.raises(ValueError, match="unique chronology_control_id"):
        assess_neotoma_chronology_quality(**data)
