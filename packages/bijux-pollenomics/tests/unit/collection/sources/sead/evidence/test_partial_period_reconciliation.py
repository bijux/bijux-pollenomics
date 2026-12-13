"""Source-ownership and nonmutation checks for partial-period reconciliation."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.partial_period_reconciliation import (
    _reconcile,
)


def fixture():
    row = {
        "site_id": 1,
        "relative_date_id": 10,
        "relative_age_label": "Quaternary",
        "relative_age_description": "Geologic period.",
        "interval_source": "relative_age_bounds",
        "time_start_bp": 100,
        "time_end_bp": 100,
    }
    site = {
        "site_id": 1,
        "site_uuid": "site-one",
        "time_start_bp": 100,
        "time_end_bp": 100,
        "relative_period_rows": [row],
        "reference_count": 0,
    }
    cache = {"source": "SEAD", "row_count": 1, "rows": [site]}
    source = {
        **row,
        "relative_age_id": 20,
        "analysis_entity_id": 30,
        "physical_sample_id": 40,
        "sample_group_id": 50,
    }
    claims = {
        "schema_version": "sead-chronology-claim-bundle.v1",
        "source_family": "sead",
        "claim_count": 1,
        "claims": [
            {
                "chronology_claim_id": "sead:site-one:relative_period:10",
                "claim_type": "relative_period",
                "original_interval_orientation": "point",
                "comparability_status": "context_only",
                "chronology_eligibility": "refused",
                "source_family": "sead",
                "source_table": "tbl_relative_dates",
                "source_record_id": "10",
                "source_native_record_id": "10",
                "subject_type": "analysis_entity",
                "subject_id": "30",
                "analysis_entity_id": 30,
                "physical_sample_id": 40,
                "sample_group_id": 50,
                "source_site_id": "1",
                "site_uuid": "site-one",
                "source_age_value": source,
            }
        ],
    }
    sites = {
        "type": "FeatureCollection",
        "features": [
            {
                "properties": {
                    "record_id": "1",
                    "site_uuid": "site-one",
                    "time_start_bp": 100,
                    "time_end_bp": 100,
                }
            }
        ],
    }
    tables = {
        "tbl_sites": [{"site_id": 1, "site_uuid": "site-one"}],
        "tbl_relative_ages": [
            {
                "relative_age_id": 20,
                "relative_age_name": "Quaternary",
                "cal_age_younger": None,
                "cal_age_older": 100,
            }
        ],
        "tbl_relative_dates": [
            {"relative_date_id": 10, "relative_age_id": 20, "analysis_entity_id": 30}
        ],
        "tbl_analysis_entities": [{"analysis_entity_id": 30, "physical_sample_id": 40}],
        "tbl_physical_samples": [{"physical_sample_id": 40, "sample_group_id": 50}],
        "tbl_sample_groups": [{"sample_group_id": 50, "site_id": 1}],
    }
    return cache, claims, sites, tables


def test_partial_period_changes_only_derived_values_without_mutation():
    inputs = fixture()
    preserved = deepcopy(inputs)
    claims, sites = _reconcile(*inputs)
    assert inputs == preserved
    assert len(claims) == len(sites) == 1
    assert claims[0]["previous"] == {
        "time_start_bp": 100,
        "time_end_bp": 100,
        "interval_source": "relative_age_bounds",
    }
    assert claims[0]["revised"] == {
        "time_start_bp": None,
        "time_end_bp": None,
        "interval_source": "unresolved",
    }
    assert claims[0]["original_interval_orientation"] == "unavailable"
    assert sites[0]["previous"] == [100, 100]
    assert sites[0]["revised"] == [None, None]


@pytest.mark.parametrize(
    "corruption",
    [
        "foreign_site",
        "missing_entity",
        "duplicate_date",
        "duplicate_cached_date",
        "missing_cached_date",
        "claim_label",
        "claim_owner",
        "site_bounds",
        "site_uuid",
        "admitted_site_uuid",
        "claim_subject",
        "claim_identity",
        "cached_boolean",
        "conflicting_source_bounds",
    ],
)
def test_reconciliation_refuses_broken_source_ownership(corruption):
    cache, claims, sites, tables = fixture()
    if corruption == "foreign_site":
        tables["tbl_sample_groups"][0]["site_id"] = 2
    elif corruption == "missing_entity":
        tables["tbl_analysis_entities"].clear()
    elif corruption == "duplicate_date":
        tables["tbl_relative_dates"].append(deepcopy(tables["tbl_relative_dates"][0]))
    elif corruption == "duplicate_cached_date":
        cache["rows"][0]["relative_period_rows"].append(
            deepcopy(cache["rows"][0]["relative_period_rows"][0])
        )
    elif corruption == "missing_cached_date":
        cache["rows"][0]["relative_period_rows"].clear()
    elif corruption == "claim_label":
        claims["claims"][0]["source_age_value"]["relative_age_label"] = "other"
    elif corruption == "claim_owner":
        claims["claims"][0]["source_site_id"] = "2"
    elif corruption == "site_bounds":
        sites["features"][0]["properties"]["time_end_bp"] = 101
    elif corruption == "site_uuid":
        sites["features"][0]["properties"]["site_uuid"] = "other"
    elif corruption == "admitted_site_uuid":
        tables["tbl_sites"][0]["site_uuid"] = "other"
    elif corruption == "claim_subject":
        claims["claims"][0]["analysis_entity_id"] = 31
    elif corruption == "claim_identity":
        claims["claims"][0]["chronology_claim_id"] = "other"
    elif corruption == "cached_boolean":
        cache["rows"][0]["relative_period_rows"][0]["time_end_bp"] = True
    else:
        cache["rows"][0]["relative_period_rows"][0]["source_age_bounds"] = {}
    with pytest.raises(ValueError):
        _reconcile(cache, claims, sites, tables)


def test_unrelated_refresh_drift_does_not_create_a_site_change():
    cache, claims, sites, tables = fixture()
    cache["rows"].append(
        {
            "site_id": 2,
            "site_uuid": "site-two",
            "relative_period_rows": [],
            "time_start_bp": 3,
            "time_end_bp": 4,
            "reference_count": 0,
        }
    )
    cache["row_count"] = 2
    _, changes = _reconcile(cache, claims, sites, tables)
    assert [change["site_id"] for change in changes] == [1]
    assert cache["rows"][1]["time_start_bp"] == 3


def test_encoded_partial_label_with_conflicting_endpoint_is_withheld():
    cache, claims, sites, tables = fixture()
    cache["rows"][0]["relative_period_rows"][0]["relative_age_label"] = "CAL_-550_AD"
    claims["claims"][0]["source_age_value"]["relative_age_label"] = "CAL_-550_AD"
    tables["tbl_relative_ages"][0]["relative_age_name"] = "CAL_-550_AD"
    claims_out, _ = _reconcile(cache, claims, sites, tables)
    assert claims_out[0]["revised"]["time_start_bp"] is None
    assert claims_out[0]["revised"]["time_end_bp"] is None


def test_mixed_scale_source_is_not_selected_as_partial_calendar():
    cache, claims, sites, tables = fixture()
    tables["tbl_relative_ages"][0]["c14_age_older"] = 110
    claims_out, sites_out = _reconcile(cache, claims, sites, tables)
    assert claims_out == []
    assert sites_out == []


def test_invalid_json_members_and_overflow_are_refused():
    from bijux_pollenomics.collection.sources.sead.evidence.partial_period_reconciliation import (
        _object,
    )

    for value in (b'{"a":1,"a":1}', b'{"a":NaN}', b'{"a":1e999999999}'):
        with pytest.raises(ValueError):
            _object(value)


def test_duplicate_claim_identity_is_refused_across_kinds():
    cache, claims, sites, tables = fixture()
    claims["claims"].append(
        {
            "chronology_claim_id": "sead:site-one:relative_period:10",
            "claim_type": "dating_range",
        }
    )
    claims["claim_count"] = 2
    with pytest.raises(ValueError, match="claim identity"):
        _reconcile(cache, claims, sites, tables)


def test_public_builder_binds_lineage_cache_admission_and_source_tables(
    tmp_path, monkeypatch
):
    import hashlib
    import json
    from types import SimpleNamespace

    from bijux_pollenomics.collection.sources.sead.acquisition import governed
    from bijux_pollenomics.collection.sources.sead.evidence.partial_period_reconciliation import (
        build_partial_period_reconciliation,
    )
    from bijux_pollenomics.evidence.sources.sead import SEAD_GOVERNED_EVIDENCE_RUN_ID

    cache, claims, sites, tables = fixture()

    def encode(value):
        return json.dumps(value, sort_keys=True).encode()

    def digest(value):
        return hashlib.sha256(value).hexdigest()

    copied = {
        f"payloads/{name}.json": encode({"table": name, "rows": rows})
        for name, rows in tables.items()
    }
    table_hashes = {name: digest(copied[f"payloads/{name}.json"]) for name in tables}
    admission = {
        "run_id": SEAD_GOVERNED_EVIDENCE_RUN_ID,
        "build_id": "build",
        "acquisition_manifest_sha256": "manifest",
        "parent_admission_sha256": "parent",
        "acquisition_bundle_sha256": "bundle",
    }
    claims.update(
        {
            "source_run_id": admission["run_id"],
            "source_build_id": "build",
            "acquisition_manifest_sha256": "manifest",
            "acquisition_bundle_sha256": "bundle",
            "table_payload_sha256": table_hashes,
        }
    )
    claim_bytes, site_bytes, cache_bytes = encode(claims), encode(sites), encode(cache)
    lineage = {
        "schema_version": "sead-normalized-surface-lineage.v1",
        "source_run_id": admission["run_id"],
        "build_id": "build",
        "acquisition_manifest_sha256": "manifest",
        "parent_admission_sha256": "parent",
        "acquisition_bundle_sha256": "bundle",
        "normalized_surface_sha256": {
            "normalized/chronology_claims.json": digest(claim_bytes),
            "normalized/nordic_environmental_sites.geojson": digest(site_bytes),
        },
    }
    lineage_bytes = encode(lineage)
    normalized = tmp_path / "sead/normalized"
    raw = tmp_path / "sead/raw"
    normalized.mkdir(parents=True)
    raw.mkdir(parents=True)
    (normalized / "source_lineage.json").write_bytes(lineage_bytes)
    (normalized / "chronology_claims.json").write_bytes(claim_bytes)
    (normalized / "nordic_environmental_sites.geojson").write_bytes(site_bytes)
    (raw / "nordic_sites.json").write_bytes(cache_bytes)
    snapshot = SimpleNamespace(admission=admission, copied_files=copied)
    monkeypatch.setattr(
        governed, "validate_governed_sead_admission", lambda *a, **k: snapshot
    )
    kwargs = {
        "lineage_sha256": digest(lineage_bytes),
        "cache_sha256": digest(cache_bytes),
    }
    result = build_partial_period_reconciliation(tmp_path, tmp_path, **kwargs)
    assert (result["claim_count"], result["site_count"]) == (1, 1)
    assert "unverified" in result["source_posture"]
    assert (raw / "nordic_sites.json").read_bytes() == cache_bytes
    (normalized / "nordic_environmental_sites.geojson").write_bytes(site_bytes + b" ")
    with pytest.raises(ValueError, match="input differs"):
        build_partial_period_reconciliation(tmp_path, tmp_path, **kwargs)
    (normalized / "nordic_environmental_sites.geojson").write_bytes(site_bytes)
    copied["payloads/tbl_relative_ages.json"] += b" "
    with pytest.raises(ValueError, match="source table identity"):
        build_partial_period_reconciliation(tmp_path, tmp_path, **kwargs)


def test_matching_complete_encoded_label_supplies_source_supported_interval():
    cache, claims, sites, tables = fixture()
    label = "CAL_1200-1250_AD"
    site = cache["rows"][0]
    row = site["relative_period_rows"][0]
    claim = claims["claims"][0]["source_age_value"]
    row["relative_age_label"] = claim["relative_age_label"] = label
    tables["tbl_relative_ages"][0]["relative_age_name"] = label
    tables["tbl_relative_ages"][0]["cal_age_older"] = 750
    for value in (row, claim, site, sites["features"][0]["properties"]):
        value["time_start_bp"] = 750
        value["time_end_bp"] = 750
    claim_changes, site_changes = _reconcile(cache, claims, sites, tables)
    assert claim_changes[0]["revised"] == {
        "time_start_bp": 700,
        "time_end_bp": 750,
        "interval_source": "encoded_relative_age_label",
    }
    assert site_changes[0]["revised"] == [700, 750]


def test_public_builder_refuses_unadmitted_source(tmp_path):
    from bijux_pollenomics.collection.sources.sead.evidence.partial_period_reconciliation import (
        build_partial_period_reconciliation,
    )

    with pytest.raises(ValueError, match="governed SEAD admission"):
        build_partial_period_reconciliation(
            tmp_path,
            tmp_path,
            lineage_sha256="0" * 64,
            cache_sha256="0" * 64,
        )
