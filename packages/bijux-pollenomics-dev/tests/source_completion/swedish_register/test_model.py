"""Source membership and owner-chain controls for the Swedish register."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
    register_records,
    select_source_occurrences,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.check import (
    expected_occurrences,
    verify_register,
)


def fixture() -> Any:
    sites = [
        {"site_id": "s1", "source_site_id": 1, "country_code": "SE"},
        {"site_id": "s2", "source_site_id": 2, "country_code": "UNASSIGNED"},
        {"site_id": "s3", "source_site_id": 3, "country_code": "NO"},
    ]
    units = [
        {"site_id": "s1", "collection_unit_id": "u1", "country_code": "SE"},
        {"site_id": "s2", "collection_unit_id": "u2", "country_code": "UNASSIGNED"},
        {"site_id": "s2", "collection_unit_id": "empty", "country_code": "UNASSIGNED"},
    ]
    datasets = [
        {
            "site_id": "s1",
            "collection_unit_id": "u1",
            "dataset_id": "d1",
            "country_code": "SE",
        },
        {
            "site_id": "s2",
            "collection_unit_id": "u2",
            "dataset_id": "d2",
            "country_code": "UNASSIGNED",
        },
    ]
    samples = [
        dict(row, sample_id=f"p{index}") for index, row in enumerate(datasets, 1)
    ]
    screen = [
        dict(
            row,
            screen_status="refused",
            lra_admission_status="refused",
            reason_codes=["age_missing"],
            owned_comparable_age_claim_ids=[],
        )
        for row in samples
    ]
    return [sites, units, datasets, samples, screen, {2}]


def test_union_preserves_unassigned_and_empty_unit() -> None:
    register = reconcile_register(*fixture())
    assert [(x["site_id"], x["query_member"]) for x in register.sites] == [
        ("s1", False),
        ("s2", True),
    ]
    assert {x["collection_unit_id"] for x in register.units} == {"u1", "u2", "empty"}
    assert all(x["lra_admission_status"] == "refused" for x in register.samples)


def test_records_keep_all_entities_and_attach_site_membership() -> None:
    records = register_records(reconcile_register(*fixture()))
    assert len(records) == 9
    assert {row["source_partition"] for row in records} == {"neotoma"}
    assert sum(row["entity_kind"] == "sample" for row in records) == 2
    empty = next(row for row in records if row["collection_unit_id"] == "empty")
    assert empty["entity_kind"] == "collection_unit"
    assert empty["dataset_id"] is None and empty["sample_id"] is None
    assert empty["query_member"] is True and empty["country_code"] == "UNASSIGNED"
    refused = next(row for row in records if row["sample_id"] == "p2")
    assert refused["reason_codes"] == ["age_missing"]
    assert refused["lra_admission_status"] == "refused"


def test_identity_projection_shares_producer_selection_without_scientific_screen() -> (
    None
):
    sites, units, datasets, samples, screen, query = fixture()
    projected = select_source_occurrences(sites, units, datasets, samples, query)
    full = register_records(
        reconcile_register(sites, units, datasets, samples, screen, query)
    )
    identity_fields = (
        "entity_kind",
        "site_id",
        "collection_unit_id",
        "dataset_id",
        "sample_id",
        "source_site_id",
        "country_code",
        "query_member",
        "source_label_sweden",
    )
    assert [{key: row[key] for key in identity_fields} for row in projected] == [
        {key: row[key] for key in identity_fields} for row in full
    ]
    assert all(row["scientific_screen_status"] == "not_assessed" for row in projected)
    assert all("lra_admission_status" not in row for row in projected)
    expected = expected_occurrences(
        {
            "site": sites,
            "collection_unit": units,
            "dataset": datasets,
            "sample": samples,
        },
        query,
    )
    assert verify_register(expected, projected)["register_occurrences"] == len(full)


def test_identity_projection_refuses_owner_swap_without_needing_screen() -> None:
    sites, units, datasets, samples, _, query = fixture()
    samples[0]["dataset_id"], samples[1]["dataset_id"] = (
        samples[1]["dataset_id"],
        samples[0]["dataset_id"],
    )
    with pytest.raises(ValueError, match="Sample owner"):
        select_source_occurrences(sites, units, datasets, samples, query)


def test_owner_swap_is_refused_even_when_counts_are_unchanged() -> None:
    args = fixture()
    args[4][0]["dataset_id"], args[4][1]["dataset_id"] = (
        args[4][1]["dataset_id"],
        args[4][0]["dataset_id"],
    )
    with pytest.raises(ValueError, match="screen"):
        reconcile_register(*args)


@pytest.mark.parametrize(
    "change",
    [
        "missing_site",
        "duplicate_sample",
        "extra_screen",
        "wrong_unit",
        "sample_moved_out",
        "dataset_moved_out",
    ],
)
def test_missing_duplicated_and_changed_owners_are_refused(change: str) -> None:
    args = deepcopy(fixture())
    if change == "missing_site":
        args[5].add(99)
    elif change == "duplicate_sample":
        args[3].append(deepcopy(args[3][0]))
    elif change == "extra_screen":
        args[4].append(dict(args[4][0], sample_id="unmatched"))
    elif change == "wrong_unit":
        args[2][0]["collection_unit_id"] = "u2"
    elif change == "sample_moved_out":
        args[3][0]["site_id"] = "s3"
        args[3][0]["country_code"] = "NO"
    else:
        args[2][0]["site_id"] = "s3"
        args[2][0]["country_code"] = "NO"
    with pytest.raises(ValueError):
        reconcile_register(*args)


def test_source_label_union_retains_unqueried_unassigned_site_and_owner_status() -> (
    None
):
    sites, units, datasets, samples, screen, query = fixture()
    sites[2]["source_geopolitical"] = ["Sweden", "unresolved subdivision"]
    sites[2]["country_code"] = "UNASSIGNED"
    register = reconcile_register(
        sites,
        units,
        datasets,
        samples,
        screen,
        query,
        owner_statuses={"d1": "quarantined"},
    )
    source_site = next(row for row in register.sites if row["site_id"] == "s3")
    assert source_site["source_label_sweden"] is True
    assert source_site["query_member"] is False
    rows = register_records(register)
    assert all(
        row["physical_group_id"] is None
        and row["physical_group_status"] == "unresolved"
        for row in rows
    )
    assert {
        row["source_owner_disposition"] for row in rows if row["dataset_id"] == "d1"
    } == {"quarantined"}


def test_source_owner_disposition_cannot_promote_historical_screen() -> None:
    sites, units, datasets, samples, screen, query = fixture()
    screen[0]["lra_admission_status"] = "admitted"
    register = reconcile_register(
        sites,
        units,
        datasets,
        samples,
        screen,
        query,
        owner_statuses={"d1": "quarantined"},
    )
    row = next(
        row
        for row in register_records(register)
        if row["sample_id"] == samples[0]["sample_id"]
    )
    assert row["lra_admission_status"] == "admitted"
    assert row["source_owner_disposition"] == "quarantined"
    assert row["current_lra_admission_status"] == "refused_source_owner"
