"""Source-owned one-sided uncertainty must not turn a date into a point."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.claims import (
    build_sead_chronology_claim_bundle_from_snapshot,
)
from tests.unit.collection.sources.sead.evidence.test_native_rows import (
    _claims,
    _snapshot,
    _tables,
)


@pytest.mark.parametrize("label", ["From", "To", "From ca.", ">"])
def test_source_limit_refuses_single_bound_without_changing_prior_epochs(
    label: str,
) -> None:
    tables = _tables()
    tables["tbl_age_types"][0]["age_type"] = "cal BP"
    tables["tbl_dating_uncertainty"] = [
        {
            "dating_uncertainty_id": 4,
            "uncertainty": label,
            "description": "source limit",
        }
    ]
    tables["tbl_analysis_dating_ranges"][0].update(
        low_value=1000,
        high_value=None,
        low_qualifier=None,
        high_qualifier=None,
        dating_uncertainty_id=4,
    )
    snapshot = _snapshot(tables)
    previous = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="bounded-v2"
    )
    revised = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="source-limits-v3"
    )
    old = next(x for x in _claims(previous) if x["claim_type"] == "dating_range")
    new = next(x for x in _claims(revised) if x["claim_type"] == "dating_range")
    assert old["chronology_eligibility"] == "eligible"
    assert new["chronology_eligibility"] == "refused"
    assert "qualified_one_sided_interval" in new["reason_codes"]
    assert new["younger_bp"] is None and new["older_bp"] is None
    assert (
        build_sead_chronology_claim_bundle_from_snapshot(
            snapshot, chronology_policy="bounded-v2"
        )
        == previous
    )
    assert revised["chronology_policy"] == "source-limits-v3"


def test_source_uncertainty_missing_reference_is_refused() -> None:
    tables = deepcopy(_tables())
    tables["tbl_age_types"][0]["age_type"] = "cal BP"
    tables["tbl_analysis_dating_ranges"][0].update(dating_uncertainty_id=99999)
    result = build_sead_chronology_claim_bundle_from_snapshot(
        _snapshot(tables), chronology_policy="source-limits-v3"
    )
    claim = next(x for x in _claims(result) if x["claim_type"] == "dating_range")
    assert claim["chronology_eligibility"] == "refused"
    assert "dating_uncertainty_reference_not_found" in claim["reason_codes"]


def test_v3_manifest_rebuilds_claim_policy_and_rejects_v2_reader() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
        build_source_limit_chronology_product,
        validate_bounded_chronology_product,
        validate_source_limit_chronology_product,
    )

    manifest, bundle = build_source_limit_chronology_product(_snapshot(_tables()))
    validate_source_limit_chronology_product(manifest, bundle)
    with pytest.raises(ValueError):
        validate_bounded_chronology_product(manifest, bundle)
    bad = deepcopy(bundle)
    bad["claim_count"] = 0
    with pytest.raises(ValueError):
        validate_source_limit_chronology_product(manifest, bad)


@pytest.mark.parametrize(
    "case", ["paired", "absent_reference", "approximate", "disputable"]
)
def test_v3_keeps_supported_non_limit_controls(case: str) -> None:
    tables = _tables()
    tables["tbl_age_types"][0]["age_type"] = "cal BP"
    row = tables["tbl_analysis_dating_ranges"][0]
    row.update(low_value=1000, high_value=None, low_qualifier=None, high_qualifier=None)
    if case == "absent_reference":
        row["dating_uncertainty_id"] = None
    else:
        row["dating_uncertainty_id"] = 4
        tables["tbl_dating_uncertainty"] = [
            {
                "dating_uncertainty_id": 4,
                "uncertainty": "From"
                if case == "paired"
                else "?"
                if case == "disputable"
                else "Ca.",
                "description": "source description",
            }
        ]
        if case == "paired":
            row["high_value"] = 1200
    bundle = build_sead_chronology_claim_bundle_from_snapshot(
        _snapshot(tables), chronology_policy="source-limits-v3"
    )
    claim = next(x for x in _claims(bundle) if x["claim_type"] == "dating_range")
    assert claim["chronology_eligibility"] == "eligible"


def test_source_limit_stays_refused_after_site_refresh() -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
        refresh_sead_repository_rows,
    )
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.service import (
        populate_sead_site_inventory_from_reader,
    )
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.table_readers import (
        MappingSeadTableReader,
    )

    tables = _tables()
    tables["tbl_age_types"][0]["age_type"] = "cal BP"
    tables["tbl_dating_uncertainty"] = [
        {
            "dating_uncertainty_id": 4,
            "uncertainty": "From",
            "description": "may be open ended",
        }
    ]
    tables["tbl_analysis_dating_ranges"][0].update(
        low_value=1000,
        high_value=None,
        low_qualifier=None,
        high_qualifier=None,
        dating_uncertainty_id=4,
    )
    for table in (
        "tbl_relative_dates",
        "tbl_analysis_entity_ages",
        "tbl_geochronology",
        "tbl_dendro_dates",
    ):
        tables[table] = []
    sites = deepcopy(tables["tbl_sites"])
    populate_sead_site_inventory_from_reader(
        sites, reader=MappingSeadTableReader(tables), bounded=True, source_limits=True
    )
    row = sites[0]["dating_range_rows"][0]
    assert row["time_start_bp"] is None and sites[0]["numeric_time_start_bp"] is None
    refresh_sead_repository_rows(sites, bounded=True, source_limits=True)
    assert row["time_start_bp"] is None and sites[0]["numeric_time_start_bp"] is None


def test_v3_direct_rows_cannot_claim_an_unverified_uncertainty_reference() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
        sead_claim_age_policy,
    )

    row = {
        "age_type": "cal BP",
        "low_value": 1000,
        "high_value": 1200,
        "time_start_bp": 1000,
        "time_end_bp": 1200,
        "dating_uncertainty_id": 4,
        "uncertainty_label": "From",
    }
    result = sead_claim_age_policy(
        "dating_range", row, bounded=True, source_limits=True
    )
    assert result["comparability_status"] == "context_only"
    assert "dating_uncertainty_reference_unverified" in result["reason_codes"]


def test_temporal_point_grouping_uses_explicit_source_limit_epoch() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        group_site_temporal_rows,
    )

    row = {
        "analysis_dating_range_id": 1,
        "analysis_entity_id": 2,
        "age_type": "cal BP",
        "low_value": 1000,
        "high_value": None,
        "time_start_bp": 1000,
        "time_end_bp": 1000,
        "dating_uncertainty_id": 4,
        "uncertainty_label": "From",
        "uncertainty_reference_status": "source_reference_resolved",
    }
    site = {"dating_range_rows": [row]}
    assert len(group_site_temporal_rows(site)) == 1
    assert group_site_temporal_rows(site, source_limits=True) == []


@pytest.mark.parametrize("entrypoint", ["policy", "claims", "refresh", "inventory"])
def test_source_limits_rejects_legacy_unbounded_mode(entrypoint: str) -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
        refresh_sead_repository_rows,
    )
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.service import (
        build_sead_site_rows_from_acquisition_tables,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.normalization import (
        normalize_sead_chronology_claims,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
        sead_claim_age_policy,
    )

    with pytest.raises(ValueError, match="source.limit.*bounded"):
        if entrypoint == "policy":
            sead_claim_age_policy("dating_range", {}, source_limits=True)
        elif entrypoint == "claims":
            normalize_sead_chronology_claims(
                [],
                provenance_record_id="fixture",
                build_id="fixture",
                source_limits=True,
            )
        elif entrypoint == "refresh":
            refresh_sead_repository_rows([], source_limits=True)
        else:
            build_sead_site_rows_from_acquisition_tables(_tables(), source_limits=True)


@pytest.mark.parametrize("label", ["<", "Before", "new provider value"])
@pytest.mark.parametrize("high_value", [None, 1200])
def test_unknown_source_uncertainty_label_is_not_inferred(
    label: str, high_value: int | None
) -> None:
    tables = _tables()
    tables["tbl_age_types"][0]["age_type"] = "cal BP"
    tables["tbl_dating_uncertainty"] = [
        {
            "dating_uncertainty_id": 4,
            "uncertainty": label,
            "description": "unknown semantics",
        }
    ]
    tables["tbl_analysis_dating_ranges"][0].update(
        low_value=1000,
        high_value=high_value,
        low_qualifier=None,
        high_qualifier=None,
        dating_uncertainty_id=4,
    )
    result = build_sead_chronology_claim_bundle_from_snapshot(
        _snapshot(tables), chronology_policy="source-limits-v3"
    )
    claim = next(x for x in _claims(result) if x["claim_type"] == "dating_range")
    assert claim["chronology_eligibility"] == "refused"
    assert "dating_uncertainty_label_unrecognized" in claim["reason_codes"]
