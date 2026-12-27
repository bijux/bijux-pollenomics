"""Exercise source occurrence conservation independently of aggregate totals."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.check import (
    expected_occurrences,
    resolved_owner_count,
    verify_register,
)


def frame() -> dict[str, list[dict[str, Any]]]:
    sites = [
        {
            "site_id": "s1",
            "source_site_id": 1,
            "country_code": "SE",
            "source_geopolitical": ["Sweden"],
        },
        {
            "site_id": "s2",
            "source_site_id": 2,
            "country_code": "UNASSIGNED",
            "source_geopolitical": ["Sweden"],
        },
        {
            "site_id": "s3",
            "source_site_id": 3,
            "country_code": "NO",
            "source_geopolitical": ["Norway"],
        },
    ]
    units = [
        {"site_id": f"s{i}", "collection_unit_id": f"u{i}", "country_code": c}
        for i, c in [(1, "SE"), (2, "UNASSIGNED"), (3, "NO")]
    ]
    datasets = [
        {**u, "dataset_id": u["collection_unit_id"].replace("u", "d")} for u in units
    ]
    samples = [{**d, "sample_id": d["dataset_id"].replace("d", "p")} for d in datasets]
    return {
        "site": sites,
        "collection_unit": units,
        "dataset": datasets,
        "sample": samples,
    }


def records(surfaces: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    sites = {row["site_id"]: row for row in surfaces["site"]}
    return [
        {
            **row,
            "entity_kind": kind,
            "source_site_id": sites[row["site_id"]]["source_site_id"],
            "query_member": sites[row["site_id"]]["source_site_id"] in {1, 2},
            "source_label_sweden": "Sweden"
            in sites[row["site_id"]]["source_geopolitical"],
        }
        for kind, rows in surfaces.items()
        for row in rows
        if row["site_id"] != "s3"
    ]


def test_exhaustive_roster_and_unresolved_country() -> None:
    source = frame()
    expected = expected_occurrences(source, {1, 2})
    summary = verify_register(expected, records(source))
    assert summary == {
        "source_occurrences": 12,
        "register_occurrences": 8,
        "dispositions": {
            "country_assigned_sweden": 4,
            "geography_unresolved": 4,
            "out_of_frame": 4,
        },
    }


def test_equal_count_omission_and_duplication_refused() -> None:
    source = frame()
    rows = records(source)
    rows[-1] = deepcopy(rows[-2])
    with pytest.raises(ValueError, match="duplicated"):
        verify_register(expected_occurrences(source, {1, 2}), rows)


def test_same_count_owner_swap_refused() -> None:
    source = frame()
    rows = records(source)
    samples = [r for r in rows if r["entity_kind"] == "sample"]
    samples[0]["dataset_id"], samples[1]["dataset_id"] = (
        samples[1]["dataset_id"],
        samples[0]["dataset_id"],
    )
    with pytest.raises(ValueError, match="owner"):
        verify_register(expected_occurrences(source, {1, 2}), rows)


def test_duplicate_source_key_refused() -> None:
    source = frame()
    source["sample"].append(deepcopy(source["sample"][0]))
    with pytest.raises(ValueError, match="duplicate source"):
        expected_occurrences(source, {1, 2})


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("source_site_id", True),
        ("source_site_id", 1.0),
        ("query_member", 1),
        ("source_label_sweden", 1),
    ],
)
def test_native_id_and_membership_do_not_accept_numeric_aliases(
    field: str, bad: object
) -> None:
    source = frame()
    rows = records(source)
    rows[0][field] = bad
    with pytest.raises(ValueError, match="type differs"):
        verify_register(expected_occurrences(source, {1, 2}), rows)


def test_resolved_alias_does_not_collapse_unresolved_occurrence() -> None:
    one = resolved_owner_count(
        ["a", "c"], {"a": ("resolved", "site1"), "c": ("unresolved", None)}
    )
    two = resolved_owner_count(
        ["a", "b", "c"],
        {
            "a": ("resolved", "site1"),
            "b": ("resolved", "site1"),
            "c": ("unresolved", None),
        },
    )
    assert one["resolved_independent_owners"] == two["resolved_independent_owners"] == 1
    assert two["source_occurrences"] == 3 and two["unresolved_occurrences"] == 1
    with pytest.raises(ValueError):
        resolved_owner_count(["a"], {"a": ("contradictory", "site1")})
