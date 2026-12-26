"""Native membership and owner changes are not hidden by equal totals."""

import json
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]

from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
    register_records,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import SCHEMA
from bijux_pollenomics_dev.source_completion.swedish_register.release_delta import (
    compare,
)


def table(placements: Any) -> Any:
    sites = [
        {"site_id": "s1", "source_site_id": 1, "country_code": "SE"},
        {"site_id": "s2", "source_site_id": 2, "country_code": "SE"},
    ]
    units = [
        {"site_id": f"s{i}", "collection_unit_id": f"u{i}", "country_code": "SE"}
        for i in (1, 2)
    ]
    datasets = [dict(unit, dataset_id=f"d{i}") for i, unit in enumerate(units, 1)]
    samples = [dict(datasets[owner - 1], sample_id=name) for name, owner in placements]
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
    register = reconcile_register(sites, units, datasets, samples, screen, {1})
    metadata = {
        "schema_version": "swedish-source-register.v2",
        "source_partition": "neotoma",
        "source_snapshot": "snapshot",
        "query_sha256": "a" * 64,
    }
    return pa.Table.from_pylist(
        register_records(register),
        schema=SCHEMA.with_metadata(
            {b"bijux.source_register": json.dumps(metadata).encode()}
        ),
    )


def test_same_count_replaced_sample_changes_membership_receipt() -> None:
    before = table([("p1", 1), ("p2", 2)])
    after = table([("p1", 1), ("p3", 2)])
    result = compare(before, after)["partitions"]["sample"]
    assert result["before_count"] == result["after_count"] == 2
    assert result["added"] == ["p3"] and result["withdrawn"] == ["p2"]
    assert result["before_membership_sha256"] != result["after_membership_sha256"]


def test_equal_membership_owner_swap_is_reported() -> None:
    before = table([("p1", 1), ("p2", 2)])
    after = table([("p1", 2), ("p2", 1)])
    result = compare(before, after)
    sample = result["partitions"]["sample"]
    assert sample["before_membership_sha256"] == sample["after_membership_sha256"]
    assert [row["id"] for row in sample["recorded_changes"]] == ["p1", "p2"]
    assert "sample_age_changes" in result["not_assessed"]


def test_identical_register_has_no_reported_key_changes() -> None:
    source = table([("p1", 1), ("p2", 2)])
    result = compare(source, source)
    assert all(
        not item["added"] and not item["withdrawn"] and not item["recorded_changes"]
        for item in result["partitions"].values()
    )
    assert "dependent_figures_and_analyses" in result["not_assessed"]


def test_changed_screen_outcome_is_not_hidden_by_stable_membership() -> None:
    before = table([("p1", 1), ("p2", 2)])
    rows = before.to_pylist()
    target = next(row for row in rows if row["sample_id"] == "p1")
    target["reason_codes"] = ["different_refusal"]
    after = pa.Table.from_pylist(rows, schema=before.schema)
    changes = compare(before, after)["partitions"]["sample"]["recorded_changes"]
    assert changes == [{"id": "p1", "fields": ["reason_codes"]}]


def test_current_source_and_admission_postures_are_explicitly_unassessed() -> None:
    before = table([("p1", 1)])
    rows = before.to_pylist()
    site = next(row for row in rows if row["entity_kind"] == "site")
    sample = next(row for row in rows if row["sample_id"] == "p1")
    new_label = not site["source_label_sweden"]
    for row in rows:
        if row["site_id"] == site["site_id"]:
            row["source_label_sweden"] = new_label
    dataset = next(
        row
        for row in rows
        if row["entity_kind"] == "dataset" and row["dataset_id"] == sample["dataset_id"]
    )
    dataset["source_owner_disposition"] = "quarantined"
    sample["source_owner_disposition"] = "quarantined"
    sample["current_lra_admission_status"] = "refused_source_owner"
    after = pa.Table.from_pylist(rows, schema=before.schema)
    result = compare(before, after)
    assert {
        "source_label_sweden",
        "source_owner_disposition",
        "current_lra_admission_status",
    } <= set(result["not_assessed"])
