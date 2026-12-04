"""Malformed native date bounds cannot become one-sided chronology."""

from copy import deepcopy
from typing import cast

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.service import (
    populate_sead_site_inventory_from_reader,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.table_readers import (
    MappingSeadTableReader,
)
from bijux_pollenomics.collection.sources.sead.evidence.claims import (
    build_sead_chronology_claim_bundle_from_snapshot,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization import (
    normalize_sead_chronology_claims,
)
from tests.unit.collection.sources.sead.evidence.test_native_rows import (
    _claims,
    _snapshot,
    _tables,
)


@pytest.mark.parametrize("kind", ["dating", "dendro"])
@pytest.mark.parametrize("native", ["broken", False, None, "__missing__"])
@pytest.mark.parametrize(
    "age_type,upper,point",
    [("cal BP", 1200, 1200), ("AD", 1700, 250), ("BC", 100, 2049)],
)
def test_source_bounds_reach_inventory_and_claim_without_false_point(
    kind: str, native: object, age_type: str, upper: int, point: int
) -> None:
    tables = _tables()
    tables["tbl_age_types"][0]["age_type"] = age_type
    for table in (
        "tbl_relative_dates",
        "tbl_analysis_entity_ages",
        "tbl_geochronology",
    ):
        tables[table] = []
    if kind == "dating":
        tables["tbl_dendro_dates"] = []
        tables["tbl_analysis_dating_ranges"][0].update(
            low_value=native, high_value=upper
        )
        row_key, native_key, claim_type = (
            "dating_range_rows",
            "low_value",
            "dating_range",
        )
    else:
        tables["tbl_analysis_dating_ranges"] = []
        tables["tbl_dendro_dates"][0].update(age_younger=native, age_older=upper)
        row_key, native_key, claim_type = (
            "dendro_date_rows",
            "age_younger",
            "dendrochronology",
        )
    missing = native == "__missing__"
    if missing:
        table = "tbl_analysis_dating_ranges" if kind == "dating" else "tbl_dendro_dates"
        del tables[table][0][native_key]
    sites = deepcopy(tables["tbl_sites"])
    if missing:
        with pytest.raises(ValueError, match="misses projected fields"):
            populate_sead_site_inventory_from_reader(
                sites, reader=MappingSeadTableReader(tables), bounded=True
            )
        return
    populate_sead_site_inventory_from_reader(
        sites, reader=MappingSeadTableReader(tables), bounded=True
    )
    row = cast(list[dict[str, object]], sites[0][row_key])[0]
    assert row[native_key] == native
    expected = (point, point) if native is None else (None, None)
    assert (row["time_start_bp"], row["time_end_bp"]) == expected
    assert (
        sites[0]["numeric_time_start_bp"],
        sites[0]["numeric_time_end_bp"],
    ) == expected
    refresh_sead_repository_rows(sites, bounded=True)
    assert (row["time_start_bp"], row["time_end_bp"]) == expected
    assert (
        sites[0]["numeric_time_start_bp"],
        sites[0]["numeric_time_end_bp"],
    ) == expected
    claims = normalize_sead_chronology_claims(
        sites, provenance_record_id="fixture", build_id="fixture", bounded=True
    )
    claim = next(item for item in claims if item["claim_type"] == claim_type)
    assert claim["chronology_eligibility"] == (
        "eligible" if native is None else "refused"
    )
    admitted = _claims(
        build_sead_chronology_claim_bundle_from_snapshot(
            _snapshot(tables), chronology_policy="bounded-v2"
        )
    )
    admitted_claim = next(item for item in admitted if item["claim_type"] == claim_type)
    assert admitted_claim["chronology_eligibility"] == claim["chronology_eligibility"]
    for projected_claim in (claim, admitted_claim):
        if native is None:
            assert "invalid_native_interval" not in projected_claim["reason_codes"]
        else:
            assert "invalid_native_interval" in projected_claim["reason_codes"]
            assert (
                "missing_or_invalid_canonical_interval"
                not in projected_claim["reason_codes"]
            )


@pytest.mark.parametrize("qualifier", ["from", "efter", "före", "unknown"])
def test_qualified_one_sided_source_is_context_not_a_point(qualifier: str) -> None:
    tables = _tables()
    for table in (
        "tbl_relative_dates",
        "tbl_analysis_entity_ages",
        "tbl_geochronology",
        "tbl_dendro_dates",
    ):
        tables[table] = []
    tables["tbl_analysis_dating_ranges"][0].update(
        low_value=1558, high_value=None, low_qualifier=qualifier, high_qualifier=None
    )
    sites = deepcopy(tables["tbl_sites"])
    populate_sead_site_inventory_from_reader(
        sites, reader=MappingSeadTableReader(tables), bounded=True
    )
    row = cast(list[dict[str, object]], sites[0]["dating_range_rows"])[0]
    assert row["low_qualifier"] == qualifier
    assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)
    assert (sites[0]["numeric_time_start_bp"], sites[0]["numeric_time_end_bp"]) == (
        None,
        None,
    )
    refresh_sead_repository_rows(sites, bounded=True)
    assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)
    claim = next(
        item
        for item in normalize_sead_chronology_claims(
            sites, provenance_record_id="fixture", build_id="fixture", bounded=True
        )
        if item["claim_type"] == "dating_range"
    )
    assert claim["chronology_eligibility"] == "refused"
    assert "qualified_one_sided_interval" in claim["reason_codes"]
    direct = deepcopy(sites)
    cast(list[dict[str, object]], direct[0]["dating_range_rows"])[0].update(
        time_start_bp=392, time_end_bp=392
    )
    direct_claim = next(
        item
        for item in normalize_sead_chronology_claims(
            direct, provenance_record_id="fixture", build_id="fixture", bounded=True
        )
        if item["claim_type"] == "dating_range"
    )
    assert direct_claim["chronology_eligibility"] == "refused"
    admitted = _claims(
        build_sead_chronology_claim_bundle_from_snapshot(
            _snapshot(tables), chronology_policy="bounded-v2"
        )
    )
    admitted_claim = next(
        item for item in admitted if item["claim_type"] == "dating_range"
    )
    assert admitted_claim["chronology_eligibility"] == "refused"
    assert "qualified_one_sided_interval" in admitted_claim["reason_codes"]
