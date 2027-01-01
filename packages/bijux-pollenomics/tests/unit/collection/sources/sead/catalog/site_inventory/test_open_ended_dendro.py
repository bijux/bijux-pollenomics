"""Open-ended source dates stay contextual through both catalogue readers."""

from __future__ import annotations

from copy import deepcopy
import json
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.sead import (
    populate_sead_site_inventory_fields,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.service import (
    populate_sead_site_inventory_from_reader,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.table_readers import (
    MappingSeadTableReader,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
    sead_claim_age_policy,
)
from tests.unit.collection.sources.sead.evidence.test_native_rows import _tables


def source_tables(
    label: str | None, *, dated: bool
) -> dict[str, list[dict[str, object]]]:
    tables = _tables()
    for name in (
        "tbl_relative_dates",
        "tbl_geochronology",
        "tbl_analysis_entity_ages",
        "tbl_analysis_dating_ranges",
    ):
        tables[name] = []
    tables["tbl_dating_uncertainty"] = [
        {
            "dating_uncertainty_id": 2,
            "uncertainty": label,
            "description": "Generated source qualifier",
        }
    ]
    tables["tbl_dendro_dates"][0].update(
        age_older=1754 if dated else None,
        age_younger=None,
        dating_uncertainty_id=2,
    )
    return tables


def enrich(
    tables: dict[str, list[dict[str, object]]], route: str
) -> tuple[dict[str, Any], dict[str, int | str]]:
    sites = deepcopy(tables["tbl_sites"])
    before = deepcopy(tables)
    calls: list[str] = []
    if route == "api":

        def fetch(
            url: str, *, params: object, headers: dict[str, str], timeout: float
        ) -> object:
            del params, timeout
            table = url.rsplit("/", 1)[-1]
            calls.append(table)
            start = int(headers["Range"].split("-", 1)[0])
            return deepcopy(tables.get(table, [])) if start == 0 else []

        summary = populate_sead_site_inventory_fields(sites, fetch_json_fn=fetch)
        assert "tbl_dating_uncertainty" in calls and "tbl_dendro_dates" in calls
    else:
        summary = populate_sead_site_inventory_from_reader(
            sites, reader=MappingSeadTableReader(tables)
        )
    assert tables == before
    site: dict[str, Any] = sites[0]
    row = site["dendro_date_rows"][0]
    assert (
        site["site_id"],
        row["sample_group_id"],
        row["physical_sample_id"],
        row["analysis_entity_id"],
        row["dataset_id"],
    ) == (1, 2, 3, 4, 5)
    assert row["age_older"] == tables["tbl_dendro_dates"][0]["age_older"]
    assert row["age_younger"] is None
    assert site["dendro_date_count"] == 1
    return site, summary


@pytest.mark.parametrize("route", ["api", "mapping"])
@pytest.mark.parametrize("label", ["From", "from", "From ca.", "To"])
def test_open_ended_dendro_does_not_create_closed_numeric_envelope(
    route: str, label: str
) -> None:
    site, summary = enrich(source_tables(label, dated=True), route)
    row = site["dendro_date_rows"][0]
    assert row["uncertainty_label"] == label
    policy = sead_claim_age_policy(
        "dendrochronology", row, bounded=True, source_limits=True
    )
    assert policy["comparability_status"] == "context_only"
    assert policy["reason_codes"] == (
        "open_ended_dendro_to_uncertainty"
        if label == "To"
        else "open_ended_dendro_from_uncertainty",
    )
    assert site["numeric_time_start_bp"] is None
    assert site["numeric_time_end_bp"] is None
    assert summary["numeric_interval_row_count"] == 0


@pytest.mark.parametrize("route", ["api", "mapping"])
@pytest.mark.parametrize("label", [None, "?", "Ca."])
def test_other_retained_qualifiers_keep_existing_finite_date_behavior(
    route: str, label: str | None
) -> None:
    site, summary = enrich(source_tables(label, dated=True), route)
    assert site["numeric_time_start_bp"] == site["numeric_time_end_bp"] == 196
    assert site["dendro_date_rows"][0]["uncertainty_label"] == (label or "")
    assert summary["numeric_interval_row_count"] == 1


@pytest.mark.parametrize("route", ["api", "mapping"])
@pytest.mark.parametrize("label", [None, "From"])
def test_missing_dates_stay_unavailable_with_source_record_retained(
    route: str, label: str | None
) -> None:
    site, summary = enrich(source_tables(label, dated=False), route)
    assert site["numeric_time_start_bp"] is None
    assert site["numeric_time_end_bp"] is None
    assert site["time_start_bp"] is None and site["time_end_bp"] is None
    assert summary["numeric_interval_row_count"] == 0


@pytest.mark.parametrize("label", ["From", "from", "From ca.", "To", None, "?", "Ca."])
def test_refresh_preserves_dendro_site_admission_posture(label: str | None) -> None:
    site, _ = enrich(source_tables(label, dated=True), "mapping")
    row = deepcopy(site["dendro_date_rows"][0])
    expected = (
        (None, None) if label in {"From", "from", "From ca.", "To"} else (196, 196)
    )
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == expected
    refresh_sead_repository_rows([site])
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == expected
    assert site["dendro_date_rows"][0] == row


def test_refresh_retains_other_finite_dendro_interval() -> None:
    tables = source_tables("From", dated=True)
    finite = deepcopy(tables["tbl_dendro_dates"][0])
    finite.update(dendro_date_id=98, age_older=1700, dating_uncertainty_id=None)
    tables["tbl_dendro_dates"].append(finite)
    sites = deepcopy(tables["tbl_sites"])
    populate_sead_site_inventory_from_reader(
        sites, reader=MappingSeadTableReader(tables)
    )
    site = sites[0]
    assert site["dendro_date_count"] == 2
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (250, 250)
    refresh_sead_repository_rows(sites)
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (250, 250)


@pytest.mark.parametrize("route", ["api", "mapping"])
def test_missing_referenced_uncertainty_is_not_a_closed_date(route: str) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
        normalize_sead_chronology_claims,
    )

    tables = source_tables("From", dated=True)
    tables["tbl_dating_uncertainty"] = []
    site, summary = enrich(tables, route)
    row = site["dendro_date_rows"][0]
    assert row["dating_uncertainty_id"] == 2
    assert row["uncertainty_reference_status"] == "source_reference_not_found"
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (None, None)
    assert summary["numeric_interval_row_count"] == 0
    policy = sead_claim_age_policy("dendrochronology", row)
    assert policy["comparability_status"] == "unresolved"
    assert policy["reason_codes"] == ("dating_uncertainty_reference_not_found",)
    site = json.loads(json.dumps(site))
    claims = normalize_sead_chronology_claims(
        [site], provenance_record_id="synthetic", build_id="test"
    )
    claim = next(item for item in claims if item["claim_type"] == "dendrochronology")
    assert claim["chronology_eligibility"] == "refused"
    assert claim["source_age_value"]["dating_uncertainty_id"] == 2
    assert "dating_uncertainty_reference_not_found" in claim["reason_codes"]
    refresh_sead_repository_rows([site])
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (None, None)
    assert (
        site["dendro_date_rows"][0]["uncertainty_reference_status"]
        == "source_reference_not_found"
    )


@pytest.mark.parametrize("present_blank", [False, True])
def test_absent_reference_and_resolved_blank_remain_distinct(
    present_blank: bool,
) -> None:
    tables = source_tables(None, dated=True)
    if not present_blank:
        tables["tbl_dendro_dates"][0]["dating_uncertainty_id"] = None
    site, summary = enrich(tables, "mapping")
    row = site["dendro_date_rows"][0]
    assert "uncertainty_reference_status" not in row
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (196, 196)
    assert summary["numeric_interval_row_count"] == 1
    assert (
        sead_claim_age_policy("dendrochronology", row)["comparability_status"]
        == "comparable"
    )


def test_legacy_unmarked_blank_label_cannot_recover_reference_outcome() -> None:
    tables = source_tables("From", dated=True)
    tables["tbl_dating_uncertainty"] = []
    site, _ = enrich(tables, "mapping")
    row = site["dendro_date_rows"][0]
    del row["uncertainty_reference_status"]
    assert row["dating_uncertainty_id"] == 2 and row["uncertainty_label"] == ""
    assert (
        sead_claim_age_policy("dendrochronology", row)["comparability_status"]
        == "comparable"
    )


@pytest.mark.parametrize("status", ["unknown", "", None, True, False, {}, [], 1])
def test_unrecognized_explicit_uncertainty_status_refuses_after_roundtrip(
    status: object,
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
        normalize_sead_chronology_claims,
    )

    tables = source_tables("From", dated=True)
    tables["tbl_dating_uncertainty"] = []
    site, _ = enrich(tables, "mapping")
    site["dendro_date_rows"][0]["uncertainty_reference_status"] = status
    site = json.loads(json.dumps(site))
    claim = next(
        row
        for row in normalize_sead_chronology_claims(
            [site], provenance_record_id="synthetic", build_id="test"
        )
        if row["claim_type"] == "dendrochronology"
    )
    assert claim["comparability_status"] == "unresolved"
    assert claim["chronology_eligibility"] == "refused"
    assert "invalid_dating_uncertainty_reference_status" in claim["reason_codes"]
    assert claim["source_age_value"]["uncertainty_reference_status"] == status
    assert claim["source_age_value"]["dating_uncertainty_id"] == 2
    refresh_sead_repository_rows([site])
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (None, None)
    assert site["dendro_date_rows"][0]["uncertainty_reference_status"] == status


@pytest.mark.parametrize("route", ["api", "mapping"])
@pytest.mark.parametrize("label", [">", "unrecognized-limit"])
def test_greater_than_and_unknown_single_bounds_remain_non_numeric(
    route: str, label: str
) -> None:
    site, summary = enrich(source_tables(label, dated=True), route)
    row = site["dendro_date_rows"][0]
    assert row["uncertainty_label"] == label
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (None, None)
    assert summary["numeric_interval_row_count"] == 0
    policy = sead_claim_age_policy("dendrochronology", row)
    assert policy["comparability_status"] == (
        "context_only" if label == ">" else "unresolved"
    )
    expected = (
        "open_ended_dendro_greater_than_uncertainty"
        if label == ">"
        else "unrecognized_dendro_single_bound_qualifier"
    )
    assert policy["reason_codes"] == (expected,)
    refresh_sead_repository_rows([site])
    assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (None, None)


def test_explicit_legacy_qualifier_epoch_remains_reproducible() -> None:
    site, _ = enrich(source_tables(">", dated=True), "mapping")
    row = site["dendro_date_rows"][0]
    assert (
        sead_claim_age_policy("dendrochronology", row)["comparability_status"]
        == "context_only"
    )
    assert (
        sead_claim_age_policy("dendrochronology", row, legacy_dendro_qualifiers=True)[
            "comparability_status"
        ]
        == "comparable"
    )


@pytest.mark.parametrize("label", ["From", "To", "uncatalogued qualifier"])
def test_bounded_projection_and_refresh_leave_qualified_point_unresolved(
    label: str,
) -> None:
    tables = source_tables(label, dated=True)
    sites = deepcopy(tables["tbl_sites"])
    populate_sead_site_inventory_from_reader(
        sites, reader=MappingSeadTableReader(tables), bounded=True
    )
    site = sites[0]
    row = cast(list[dict[str, Any]], site["dendro_date_rows"])[0]
    assert row["age_older"] == 1754 and row["age_younger"] is None
    assert row["uncertainty_label"] == label
    for _ in range(2):
        assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)
        assert (site["numeric_time_start_bp"], site["numeric_time_end_bp"]) == (
            None,
            None,
        )
        refresh_sead_repository_rows(sites, bounded=True)
    assert row["age_older"] == 1754 and row["uncertainty_label"] == label


def test_bounded_missing_qualifier_reference_does_not_emit_a_point() -> None:
    tables = source_tables("From", dated=True)
    tables["tbl_dating_uncertainty"] = []
    sites = deepcopy(tables["tbl_sites"])
    populate_sead_site_inventory_from_reader(
        sites, reader=MappingSeadTableReader(tables), bounded=True
    )
    row = cast(list[dict[str, Any]], sites[0]["dendro_date_rows"])[0]
    assert row["uncertainty_reference_status"] == "source_reference_not_found"
    assert row["age_older"] == 1754
    for _ in range(2):
        assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)
        refresh_sead_repository_rows(sites, bounded=True)
