from __future__ import annotations

from copy import deepcopy
import json
from typing import Any

from jsonschema import Draft202012Validator
import pytest

from .support import (
    EVENT_SCHEMA_PATH as _EVENT_SCHEMA_PATH,
)
from .support import (
    _chronology,
    _derive,
    _mapping,
    _membership,
    _observation,
    _site,
)


def test_derives_separate_resolution_events_with_union_reconciliation() -> None:
    memberships = [
        _membership("observation:1", "concept:1"),
        _membership("observation:2", "concept:2"),
    ]
    mappings = [
        _mapping("concept:1", "taxon:triticum"),
        _mapping(
            "concept:2",
            "taxon:hordeum",
            roles=("direct_crop_confirmed", "cultivated"),
            source_variable_id="neotoma:variable:hordeum",
            source_taxon_id=2,
            source_reported_name="Hordeum",
        ),
    ]
    observations = [
        _observation("observation:1"),
        _observation(
            "observation:2",
            source_variable_id="neotoma:variable:hordeum",
            source_taxon_id=2,
            source_reported_name="Hordeum",
        ),
    ]

    result = _derive(
        memberships=memberships, mappings=mappings, observations=observations
    )

    by_resolution: dict[str, list[Any]] = {}
    for event in result.events:
        by_resolution.setdefault(event.resolution, []).append(event)
    assert len(by_resolution["whole_pollen"]) == 1
    assert by_resolution["whole_pollen"][0].observation_ids == (
        "observation:1",
        "observation:2",
    )
    assert len(by_resolution["ecological_group"]) == 1
    assert len(by_resolution["ecological_subgroup"]) == 1
    assert len(by_resolution["ecological_role"]) == 2
    assert len(by_resolution["taxon"]) == 2
    assert result.reconciliation.eligible_observation_count == 2
    assert result.reconciliation.role_membership_count == 3
    assert result.reconciliation.role_unique_observation_count == 2
    counts = dict(result.reconciliation.unique_observation_counts_by_resolution)
    assert counts == {
        "whole_pollen": 2,
        "ecological_group": 2,
        "ecological_subgroup": 2,
        "ecological_role": 2,
        "taxon": 2,
    }
    assert result.derivation_status == "materialized"


def test_published_events_validate_against_normative_json_schema() -> None:
    schema = json.loads(_EVENT_SCHEMA_PATH.read_bytes())
    validator = Draft202012Validator(schema)
    published_events = _derive().as_dict()["events"]
    assert isinstance(published_events, list)

    errors = [
        error.message
        for event in published_events
        for error in validator.iter_errors(event)
    ]

    assert not errors
    assert all(
        not {
            "measurement_semantics_id",
            "evidence_method_id",
            "method_compatibility_key",
            "subject_granularity",
            "preaggregation_valid",
            "role_membership_explicit",
            "temporal_contract_version",
        }
        & set(event)
        for event in published_events
        if isinstance(event, dict)
    )


def test_unreferenced_lookup_rows_do_not_change_observation_derived_result() -> None:
    baseline = _derive()
    unused_site = {
        **_site(),
        "site_id": "neotoma:site:unused",
        "latitude": 60.0,
    }
    unused_chronology = {
        **_chronology(),
        "chronology_claim_id": "neotoma:age-claim:unused",
        "source_record_id": "neotoma:sample:unused",
        "site_id": "neotoma:site:unused",
    }

    with_unused_lookups = _derive(
        sites=[_site(), unused_site],
        chronologies=[_chronology(), unused_chronology],
    )

    assert with_unused_lookups == baseline


def test_identical_membership_is_deduplicated_without_double_counting() -> None:
    membership = _membership("observation:1", "concept:1")

    result = _derive(memberships=[membership, deepcopy(membership)])

    assert result.reconciliation.input_membership_count == 2
    assert result.reconciliation.unique_observation_count == 1
    assert result.reconciliation.duplicate_membership_count == 1
    assert result.reconciliation.identical_duplicate_membership_count == 1
    assert result.reconciliation.conflicting_duplicate_membership_count == 0
    assert result.reconciliation.eligible_observation_count == 1
    assert all(event.observation_ids == ("observation:1",) for event in result.events)


def test_identical_duplicate_source_observation_is_counted_and_refused() -> None:
    observation = _observation("observation:1")

    result = _derive(observations=[observation, deepcopy(observation)])

    assert not result.events
    assert [row.reason_code for row in result.refusals] == [
        "duplicate_source_observation"
    ]
    assert result.reconciliation.input_source_observation_count == 2
    assert result.reconciliation.duplicate_source_observation_count == 1
    assert result.reconciliation.identical_duplicate_source_observation_count == 1
    assert result.reconciliation.unique_observation_count == 1
    assert result.reconciliation.refused_observation_count == 1


@pytest.mark.parametrize(
    ("status", "reason"),
    (
        ("unmapped", "classification_unmapped"),
        ("contested", "classification_ambiguous"),
        ("refused", "classification_ambiguous"),
        ("not_applicable", "classification_not_applicable"),
    ),
)
def test_nonaccepted_memberships_receive_explicit_refusals(
    status: str, reason: str
) -> None:
    result = _derive(
        memberships=[_membership("observation:1", "concept:1", status)],
        mappings=[],
    )

    assert not result.events
    assert [row.reason_code for row in result.refusals] == [reason]
    assert result.reconciliation.eligible_observation_count == 0
    assert result.reconciliation.refused_observation_count == 1


def test_conflicting_memberships_are_ambiguous_and_never_emit_events() -> None:
    result = _derive(
        memberships=[
            _membership("observation:1", "concept:1"),
            _membership("observation:1", "concept:2"),
        ],
        mappings=[
            _mapping("concept:1", "taxon:triticum"),
            _mapping("concept:2", "taxon:hordeum"),
        ],
    )

    assert not result.events
    assert result.refusals[0].reason_code == "ambiguous_classification_membership"
    assert result.reconciliation.unique_observation_count == 1
    assert result.reconciliation.refused_observation_count == 1
    assert result.reconciliation.input_membership_count == 2
    assert result.reconciliation.duplicate_membership_count == 1
    assert result.reconciliation.identical_duplicate_membership_count == 0
    assert result.reconciliation.conflicting_duplicate_membership_count == 1


def test_source_observation_without_membership_is_never_silently_omitted() -> None:
    result = _derive(
        memberships=[], mappings=[], observations=[_observation("observation:1")]
    )

    assert not result.events
    assert result.refusals[0].reason_code == "classification_membership_missing"
    assert result.reason_codes == ("classification_membership_missing",)
    assert result.reconciliation.input_membership_count == 0
    assert result.reconciliation.input_source_observation_count == 1
    assert result.reconciliation.unique_observation_count == 1


@pytest.mark.parametrize(
    ("site", "chronology", "reason"),
    (
        (_site(latitude=None), _chronology(), "missing_or_invalid_coordinates"),
        (
            _site(),
            _chronology(
                comparability_status="context_only", younger_bp=None, older_bp=None
            ),
            "non_comparable_chronology",
        ),
        (
            _site(),
            _chronology(younger_bp=5600, older_bp=5500),
            "non_comparable_chronology",
        ),
        (
            _site(),
            _chronology(younger_bp=-1, older_bp=0),
            "non_comparable_chronology",
        ),
    ),
)
def test_missing_coordinates_and_noncomparable_time_fail_closed(
    site: dict[str, object], chronology: dict[str, object], reason: str
) -> None:
    result = _derive(sites=[site], chronologies=[chronology])

    assert not result.events
    assert result.refusals[0].reason_code == reason


def test_zero_bp_is_preserved_as_a_valid_canonical_interval() -> None:
    result = _derive(chronologies=[_chronology(younger_bp=0, older_bp=0)])

    assert result.events
    assert all(event.younger_bp == 0 and event.older_bp == 0 for event in result.events)


@pytest.mark.parametrize(
    "status",
    ["invalid_source_reference", "source_chronology_not_found", "unknown", None],
)
def test_explicitly_selected_invalid_chronology_reference_is_refused(
    status: object,
) -> None:
    chronology = _chronology()
    chronology["chronology_reference_status"] = status
    result = _derive(chronologies=[chronology])
    assert not result.events
    assert result.refusals[0].reason_code == "invalid_source_chronology_reference"


def test_legacy_unmarked_explicitly_selected_chronology_remains_eligible() -> None:
    result = _derive(chronologies=[_chronology()])
    assert result.events


@pytest.mark.parametrize("status", [None, "not_recorded"])
def test_legacy_unresolved_scalar_model_refuses_direct_event(
    status: str | None,
) -> None:
    chronology = _chronology()
    chronology.update(chronology_id=None, source_payload={"chronologyid": 99})
    if status is not None:
        chronology["chronology_reference_status"] = status
    result = _derive(chronologies=[chronology])
    assert not result.events
    assert result.refusals[0].reason_code == "invalid_source_chronology_reference"


@pytest.mark.parametrize("source_id", [None, "", "  ", "null"])
def test_legacy_absent_model_reference_is_not_inferred_as_unresolved(
    source_id: object,
) -> None:
    chronology = _chronology()
    chronology.update(chronology_id=None, source_payload={"chronologyid": source_id})
    assert _derive(chronologies=[chronology]).events


def test_legacy_resolved_model_reference_remains_eligible() -> None:
    chronology = _chronology()
    chronology.update(
        chronology_id="neotoma:chronology:99", source_payload={"chronologyid": 99}
    )
    assert _derive(chronologies=[chronology]).events


@pytest.mark.parametrize("source_id", [False, True])
def test_legacy_boolean_model_reference_refuses_direct_event(source_id: bool) -> None:
    chronology = _chronology()
    chronology.update(chronology_id=None, source_payload={"chronologyid": source_id})
    result = _derive(chronologies=[chronology])
    assert not result.events
    assert result.refusals[0].reason_code == "invalid_source_chronology_reference"


@pytest.mark.parametrize("source_id", [False, True])
def test_legacy_boolean_taxon_identifier_refuses_direct_event(source_id: bool) -> None:
    observation = _observation("observation:1", source_taxon_id=source_id)
    result = _derive(observations=[observation])
    assert not result.events
    assert result.refusals[0].reason_code == "invalid_source_taxon_identifier"


def test_invalid_taxon_identifier_status_refuses_explicit_classification_event() -> (
    None
):
    observation = _observation("observation:1")
    observation["source_taxon_identifier_status"] = "invalid_source_identifier"
    result = _derive(observations=[observation])
    assert not result.events
    assert result.refusals[0].reason_code == "invalid_source_taxon_identifier"


@pytest.mark.parametrize(
    "payload",
    [
        {"value": 0, "units": "NISP"},
        {"value": None, "units": "NISP"},
        {"value": 3, "units": "grains/ml"},
        {"units": "NISP"},
    ],
)
def test_embedded_source_must_support_projected_positive_event(
    payload: dict[str, object],
) -> None:
    observation = _observation("observation:1")
    observation.update(source_unit="NISP", source_payload=payload)
    result = _derive(observations=[observation])
    assert not result.events
    assert result.refusals[0].reason_code == "inconsistent_source_projection"


def test_matching_embedded_positive_source_and_legacy_missing_payload() -> None:
    observation = _observation("observation:1")
    observation.update(source_unit="NISP", source_payload={"value": 3, "units": "NISP"})
    assert len(_derive(observations=[observation]).events) == 5
    del observation["source_payload"]
    assert len(_derive(observations=[observation]).events) == 5


@pytest.mark.parametrize("field", ["subject_id", "sample_id"])
def test_selected_chronology_cannot_name_another_sample(field: str) -> None:
    chronology = _chronology()
    chronology[field] = "neotoma:sample:2"
    result = _derive(chronologies=[chronology])
    assert not result.events
    assert result.refusals[0].reason_code == "source_relation_mismatch"


@pytest.mark.parametrize("field", ["dataset_id", "collection_unit_id"])
def test_selected_chronology_owner_aliases_must_match(field: str) -> None:
    observation = _observation("observation:1")
    chronology = _chronology()
    observation[field] = "owner:1"
    chronology[field] = "owner:2"
    result = _derive(observations=[observation], chronologies=[chronology])
    assert not result.events
    assert result.refusals[0].reason_code == "source_relation_mismatch"
    chronology[field] = "owner:1"
    assert (
        len(_derive(observations=[observation], chronologies=[chronology]).events) == 5
    )


@pytest.mark.parametrize("field", ["dataset_id", "collection_unit_id"])
@pytest.mark.parametrize("owner", ["observation", "chronology"])
def test_one_sided_legacy_owner_alias_remains_admissible(
    field: str, owner: str
) -> None:
    observation = _observation("observation:1")
    chronology = _chronology()
    target = observation if owner == "observation" else chronology
    target[field] = "owner:1"
    assert (
        len(_derive(observations=[observation], chronologies=[chronology]).events) == 5
    )
    target[field] = ""
    result = _derive(observations=[observation], chronologies=[chronology])
    assert not result.events
    assert result.refusals[0].reason_code == "source_relation_mismatch"


def test_selected_claim_without_identity_cannot_hide_another_selected_claim() -> None:
    identified = _chronology()
    missing_id = {**_chronology(younger_bp=3000, older_bp=3000)}
    del missing_id["chronology_claim_id"]
    for claims in ([identified, missing_id], [missing_id, identified]):
        result = _derive(chronologies=claims)
        assert not result.events
        assert result.refusals[0].reason_code == "ambiguous_selected_chronology"
    result = _derive(chronologies=[missing_id])
    assert not result.events
    assert result.refusals[0].reason_code == "invalid_source_chronology_reference"


def test_second_sample_at_same_site_retains_its_own_chronology() -> None:
    second = _observation("observation:2", sample_id="neotoma:sample:2")
    second_claim = {
        **_chronology(younger_bp=3000, older_bp=3000),
        "source_record_id": "neotoma:sample:2",
        "subject_id": "neotoma:sample:2",
        "chronology_claim_id": "neotoma:age-claim:2",
    }
    result = _derive(
        memberships=[
            _membership("observation:1", "concept:1"),
            _membership("observation:2", "concept:1"),
        ],
        observations=[_observation("observation:1"), second],
        chronologies=[_chronology(), second_claim],
    )
    assert len(result.events) == 10
    assert not result.refusals
