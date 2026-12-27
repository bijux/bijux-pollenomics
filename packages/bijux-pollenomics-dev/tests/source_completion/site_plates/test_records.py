"""Plate rows retain owners and separate zero, unknown and unavailable layers."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.records import (
    plate_records,
)


def fixture() -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    owner = {
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "dataset_id": "neotoma:dataset:3",
        "sample_id": "neotoma:sample:4",
    }
    sample = {
        **owner,
        "source_use_status": "permitted",
        "depth": "10.00000000000000001",
        "depth_unit": "cm",
    }
    observations = [
        {
            **owner,
            "observation_id": "native:one",
            "variable_id": "literal:Secale",
            "source_use_status": "permitted",
            "source_reported_name": "Secale",
            "source_unit": "NISP",
            "exact_numeric_value": "0",
            "observation_status": "reported_zero",
            "depth": sample["depth"],
        }
    ]
    dossier = {
        "site_id": owner["site_id"],
        "native_site_id": 1,
        "name": "Ångermanälvens sjö — mycket långt svenskt namn",
        "registered_samples": 1,
        "dataset_timeline": [{**owner, "chronology_source_status": "permitted"}],
        "source_age_claims": [
            {
                **owner,
                "chronology_id": None,
                "chronology_claim_id": "source-claim:1",
                "source_age": {"age": None, "younger": 100, "older": 200},
            }
        ],
    }
    return dossier, observations, [sample]


def test_exact_rows_statuses_and_source_age_claims() -> None:
    dossier, observations, samples = fixture()
    observations.append(
        {
            **observations[0],
            "observation_id": None,
            "variable_id": "unreported",
            "exact_numeric_value": None,
            "observation_status": "unreported_not_measured_zero",
        }
    )
    rows = plate_records(dossier, observations, samples).rows
    assert rows[0]["value"] == "0" and rows[0]["depth"] == samples[0]["depth"]
    assert (
        rows[1]["value"] is None and rows[1]["status"] == "unreported_not_measured_zero"
    )
    assert (
        rows[2]["chronology_id"] is None
        and rows[2]["status"] == "source_claim_unreviewed"
    )
    assert all(
        row["value"] is None
        for row in rows
        if row["role"] in {"regional", "local", "recent_change", "approved_age"}
    )
    assert len({r["figure_row_id"] for r in rows}) == len(rows)
    assert [r["figure_row_id"] for r in rows] == [
        r["figure_row_id"] for r in plate_records(dossier, observations, samples).rows
    ]


@pytest.mark.parametrize("change", ["owner", "depth", "duplicate", "zero"])
def test_invalid_source_binding_refuses(change: str) -> None:
    dossier, observations, samples = fixture()
    if change == "owner":
        observations[0]["dataset_id"] = "foreign"
    elif change == "depth":
        observations[0]["depth"] = "11"
    elif change == "duplicate":
        observations.append(deepcopy(observations[0]))
    else:
        observations[0]["exact_numeric_value"] = "1"
    with pytest.raises(ValueError):
        plate_records(dossier, observations, samples)


def test_denied_source_is_not_parsed_or_disclosed() -> None:
    dossier, observations, samples = fixture()
    samples[0]["source_use_status"] = "blocked"
    observations[0]["exact_numeric_value"] = object()
    observations[0]["depth"] = object()
    dossier["source_age_claims"][0]["source_age"] = None
    rows = plate_records(dossier, observations, samples).rows
    assert (
        rows[0]["status"] == "source_use_refused"
        and rows[0]["value"] is None
        and rows[0]["depth"] is None
    )
    assert rows[0]["observation_id"] is None and rows[0]["variable_id"] is None


def test_independent_chronology_denial_does_not_parse_the_claim() -> None:
    dossier, observations, samples = fixture()
    dossier["dataset_timeline"][0]["chronology_source_status"] = "refused"
    dossier["source_age_claims"][0]["source_age"] = object()
    rows = plate_records(dossier, observations, samples).rows
    assert rows[0]["value"] == "0"
    assert rows[1]["source_age_json"] is None
    assert rows[1]["status"] == "source_age_use_refused"
    assert rows[1]["chronology_id"] is None and rows[1]["chronology_claim_id"] is None
    assert rows[1]["depth"] == samples[0]["depth"]


def test_unresolved_native_chronology_keeps_its_source_ordinal() -> None:
    dossier, observations, samples = fixture()
    dossier["source_age_claims"][0].update(
        chronology_claim_id=None,
        chronology_id=None,
        native_age_ordinal=0,
        status="unresolved_native_chronology_identity",
    )
    row = plate_records(dossier, observations, samples).rows[1]
    assert row["chronology_id"] is None and row["chronology_claim_id"] is None
    assert row["native_age_ordinal"] == 0
    assert row["status"] == "source_chronology_identity_unresolved"
    assert row["source_age_json"] is not None


def test_parent_without_samples_receives_explicit_unavailable_observation() -> None:
    dossier, _, _ = fixture()
    dossier["registered_samples"] = 0
    dossier["source_age_claims"] = []
    rows = plate_records(dossier, [], []).rows
    assert rows[0]["role"] == "observed"
    assert rows[0]["status"] == "unavailable_no_observation_rows"
    assert all(row["value"] is None for row in rows)


@pytest.mark.parametrize("authority", ["permitted", "refused", "unavailable"])
def test_sample_without_age_claim_gets_owned_distinct_disposition(
    authority: str,
) -> None:
    dossier, observations, samples = fixture()
    dossier["source_age_claims"] = []
    dossier["dataset_timeline"][0]["chronology_source_status"] = authority
    row = plate_records(dossier, observations, samples).rows[1]
    assert row["sample_id"] == samples[0]["sample_id"]
    assert row["depth"] == samples[0]["depth"] and row["source_age_json"] is None
    assert (
        row["status"]
        == {
            "permitted": "source_age_unreported_in_assessed_projection",
            "refused": "source_age_use_refused",
            "unavailable": "source_age_authority_unavailable",
        }[authority]
    )


def test_sample_without_observations_keeps_owned_depth_and_unknown_value() -> None:
    dossier, _, samples = fixture()
    row = plate_records(dossier, [], samples).rows[0]
    assert row["sample_id"] == samples[0]["sample_id"]
    assert row["depth"] == samples[0]["depth"] and row["value"] is None
    assert row["status"] == "unreported_no_observation_rows"


def test_count_denial_does_not_suppress_independently_granted_chronology() -> None:
    dossier, observations, samples = fixture()
    samples[0]["source_use_status"] = "blocked"
    samples[0]["depth"] = object()
    observations.append({**observations[0], "observation_id": "protected-second"})
    rows = plate_records(dossier, observations, samples).rows
    assert len([r for r in rows if r["role"] == "observed"]) == 1
    assert rows[0]["variable_id"] is None and rows[0]["observation_id"] is None
    assert rows[1]["source_age_json"] is not None and rows[1]["depth"] is None
    assert rows[1]["status"] == "source_claim_unreviewed"


@pytest.mark.parametrize("change", ["Boolean sample counter", "repeated dataset owner"])
def test_dossier_roster_types_and_multiplicity_refuse(change: str) -> None:
    dossier, observations, samples = fixture()
    if change == "Boolean sample counter":
        dossier["registered_samples"] = True
    else:
        dossier["dataset_timeline"].append(deepcopy(dossier["dataset_timeline"][0]))
    with pytest.raises(ValueError):
        plate_records(dossier, observations, samples)


@pytest.mark.parametrize("status", ["produced", "supported", "available", "completed"])
def test_supported_model_state_requires_an_actual_bound_owner(status: str) -> None:
    dossier, observations, samples = fixture()
    dossier["planned_products"] = [{"role": "local", "status": status}]
    with pytest.raises(ValueError, match="bound owner product"):
        plate_records(dossier, observations, samples)


def test_supported_approved_age_state_is_not_silently_relabelled() -> None:
    dossier, observations, samples = fixture()
    dossier["observed_profile"] = {"age_panel_status": "available"}
    with pytest.raises(ValueError, match="bound owner product"):
        plate_records(dossier, observations, samples)
