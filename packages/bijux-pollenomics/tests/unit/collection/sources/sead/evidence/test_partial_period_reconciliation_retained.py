"""Exercise the governed reconciliation against exact retained source inputs."""

from collections import Counter
import hashlib
import os
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.partial_period_reconciliation import (
    build_partial_period_reconciliation,
)


def test_governed_retained_partial_period_reconciliation():
    root_value = os.environ.get("BIJUX_SEAD_RECONCILIATION_DATA_ROOT")
    authority_value = os.environ.get("BIJUX_SEAD_RECONCILIATION_AUTHORITY_ROOT")
    if not root_value or not authority_value:
        pytest.skip(
            "exact retained SEAD data and historical authority are not configured"
        )
    root = Path(root_value)
    authority = Path(authority_value)
    if not root.is_absolute() or not authority.is_absolute():
        raise ValueError("SEAD retained source roots must be absolute")
    cache = root / "sead/raw/nordic_sites.json"
    lineage = root / "sead/normalized/source_lineage.json"
    old_cache = hashlib.sha256(cache.read_bytes()).hexdigest()
    old_lineage = hashlib.sha256(lineage.read_bytes()).hexdigest()
    assert (
        old_cache == "d864d2636763c76c8ffe51983a9e5c6f8d517a0aae33ea640635bd911f7960a6"
    )
    assert (
        old_lineage
        == "86d539d9a1a26ff39b61859f0d100e0afdbf8775c73207982f368b89e766f010"
    )
    result = build_partial_period_reconciliation(
        root,
        authority,
        lineage_sha256=old_lineage,
        cache_sha256=old_cache,
    )
    assert (result["claim_count"], result["site_count"]) == (323, 32)
    assert Counter(row["relative_age_id"] for row in result["claims"]) == {
        390: 173,
        452: 141,
        659: 6,
        1026: 1,
        1027: 1,
        1135: 1,
    }
    assert all(row["revised"]["time_start_bp"] is None for row in result["claims"])
    assert all(row["revised"]["time_end_bp"] is None for row in result["claims"])
    site = next(row for row in result["sites"] if row["site_id"] == 4519)
    assert site["previous"] == [1400, 1949]
    assert site["refreshed_baseline"] == [1400, 1400]
    assert site["revised"] == [None, None]
    assert hashlib.sha256(cache.read_bytes()).hexdigest() == old_cache
    assert hashlib.sha256(lineage.read_bytes()).hexdigest() == old_lineage


def test_retained_source_reconciliation_preserves_eleven_sole_label_sites():
    """Reconcile tracked source bytes; full governed admission is a separate test."""
    import json

    from bijux_pollenomics.collection.sources.boundaries.store import (
        load_repository_country_boundaries,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.partial_period_reconciliation import (
        _reconcile,
    )
    from bijux_pollenomics.core.repository import repository_data_root
    from bijux_pollenomics.reporting.map_document.evidence_projection.sead.partial_period_comparison import (
        compare_partial_period_sites,
    )

    root = repository_data_root(__file__) / "sead"
    source = root / (
        "raw/acquisitions/sead-live-d1fd2058913372eda1c12e526e0eb7c8a6cec415e9f9e9b5b92b8896597b35ac/payloads"
    )
    pins = {
        "tbl_sites": "b5cb28e935fdd2293999ffce7fe72c064571d4f7fc9e98b5e8bc4681a2b93479",
        "tbl_relative_ages": "c5346bc1b091d2a738458e5df6d131a52306e55749034a673b6d1ecc4a6bf327",
        "tbl_relative_dates": "d0f404fee3b0e125c1b7584a901ce4be74d2f4137dc4ac1ec8a3baff29d857eb",
        "tbl_analysis_entities": "511208fed7e47db0eb166f56857092ab3a47390a03c743f32bce4ec6101705a5",
        "tbl_physical_samples": "591d9daa71af52f5772d50d888601ccef95db1a1e4ad87a82d922c85c15fe818",
        "tbl_sample_groups": "aa7e68c8aaafb2b7499f6b163a4abeba4e5dffccd411a8158fad283b4fb15065",
    }
    tables = {}
    for name, expected in pins.items():
        payload = (source / f"{name}.json").read_bytes()
        assert hashlib.sha256(payload).hexdigest() == expected
        document = json.loads(payload)
        assert document["table"] == name
        tables[name] = document["rows"]

    def read_pinned(relative, expected):
        payload = (root / relative).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == expected
        return json.loads(payload)

    cache = read_pinned(
        "raw/nordic_sites.json",
        "d864d2636763c76c8ffe51983a9e5c6f8d517a0aae33ea640635bd911f7960a6",
    )
    claims = read_pinned(
        "normalized/chronology_claims.json",
        "8699d529912a90affd546b6a357fca1015fe2dda81621667286e6e95c537a470",
    )
    sites = read_pinned(
        "normalized/nordic_environmental_sites.geojson",
        "d05e7f20d9a3b8a870a94570461899e4d403bae4c05dd65ca94f1120d8809bd0",
    )
    lineage = read_pinned(
        "normalized/source_lineage.json",
        "86d539d9a1a26ff39b61859f0d100e0afdbf8775c73207982f368b89e766f010",
    )
    assert lineage["schema_version"] == "sead-normalized-surface-lineage.v1"
    assert lineage["source_run_id"] == claims["source_run_id"]
    assert lineage["build_id"] == claims["source_build_id"]
    assert (
        lineage["acquisition_manifest_sha256"] == claims["acquisition_manifest_sha256"]
    )
    assert (
        lineage["normalized_surface_sha256"]["normalized/chronology_claims.json"]
        == "8699d529912a90affd546b6a357fca1015fe2dda81621667286e6e95c537a470"
    )
    assert (
        lineage["normalized_surface_sha256"][
            "normalized/nordic_environmental_sites.geojson"
        ]
        == "d05e7f20d9a3b8a870a94570461899e4d403bae4c05dd65ca94f1120d8809bd0"
    )
    assert all(
        claims["table_payload_sha256"][name] == pin for name, pin in pins.items()
    )
    claim_changes, site_changes = _reconcile(cache, claims, sites, tables)
    assert len(claim_changes) == 323
    assert len(site_changes) == 32
    changes_by_site = {row["site_id"]: row for row in site_changes}
    changes_by_date = {row["relative_date_id"]: row for row in claim_changes}
    assert len(changes_by_site) == len(site_changes)
    assert len(changes_by_date) == len(claim_changes)
    expected = {
        3485: ("Quaternary", 3),
        3512: ("Quaternary", 3),
        3520: ("Quaternary", 6),
        3523: ("Quaternary", 3),
        3607: ("Quaternary", 6),
        3611: ("Quaternary", 6),
        3617: ("Post Reformation", 141),
        3663: ("Quaternary", 30),
        3715: ("Quaternary", 4),
        3742: ("Quaternary", 3),
        3776: ("Quaternary", 3),
    }
    retained = {row["site_id"]: row for row in cache["rows"]}
    for site_id, (label, count) in expected.items():
        site = retained[site_id]
        periods = site["relative_period_rows"]
        assert len(periods) == count
        assert {row["relative_age_label"] for row in periods} == {label}
        assert site["dating_range_rows"] == []
        assert site["dendro_date_rows"] == []
        change = changes_by_site[site_id]
        assert change["revised"] == [None, None]
        for period in periods:
            revised = changes_by_date[period["relative_date_id"]]["revised"]
            assert revised == {
                "time_start_bp": None,
                "time_end_bp": None,
                "interval_source": "unresolved",
            }

    comparison = compare_partial_period_sites(
        cache,
        sites,
        {
            "schema_version": "sead-source-bound-partial-period-reconciliation.v1",
            "site_count": len(site_changes),
            "sites": site_changes,
        },
        load_repository_country_boundaries(root.parent),
    )
    projected = {row["site_id"]: row for row in comparison["sites"]}
    assert projected.keys() == changes_by_site.keys()
    for site_id in expected:
        assert projected[site_id]["reconciled"]["declared_interval_bp"] == [None, None]
        assert projected[site_id]["reconciled"]["interval_bp"] is None
        assert projected[site_id]["reconciled"]["admission"] == "contextual"
    site_4519 = projected[4519]
    assert site_4519["retained"]["declared_interval_bp"] == [1400, 1949]
    assert site_4519["refreshed"]["declared_interval_bp"] == [1400, 1400]
    assert site_4519["reconciled"]["declared_interval_bp"] == [None, None]
    assert site_4519["reconciled"]["summary_label"] == "CAL_-550_AD"
    assert site_4519["reconciled"]["interval_bp"] is None

    # Exercise the actual retained site through the same projection and browser
    # filter used by the map. The reconciled envelope is diagnostic, not a
    # replacement for the historical product or permission to publish it.
    from copy import deepcopy
    import shutil
    import subprocess

    from bijux_pollenomics.collection.exports.context_points import (
        context_points_geojson,
    )
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
        refresh_sead_repository_rows,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )
    from bijux_pollenomics.reporting.context.points.external import (
        build_external_point_layer,
    )
    from bijux_pollenomics.reporting.map_document.template import MAP_DOCUMENT_TEMPLATE
    from bijux_pollenomics.reporting.map_document.temporal_admission import (
        feature_temporal_admission,
    )

    row = deepcopy(retained[4519])
    refresh_sead_repository_rows([row], legacy_historical_years=True)
    row["time_start_bp"], row["time_end_bp"] = changes_by_site[4519]["revised"]
    boundaries = load_repository_country_boundaries(root.parent)
    points = normalize_sead_rows([row], boundaries)
    [feature] = build_external_point_layer(context_points_geojson(points))["features"]
    assert feature["evidence_row_id"] == "4519"
    assert feature_temporal_admission(feature) == ("contextual", None)
    assert feature["temporal_semantics"]["summary_label"] == "CAL_-550_AD"
    node = shutil.which("node")
    assert node is not None, "Node.js is required to verify browser temporal filtering"
    start = MAP_DOCUMENT_TEMPLATE.index("function finiteTimeValue")
    end = MAP_DOCUMENT_TEMPLATE.index("function pointFeatureInTimeWindow", start)
    script = (
        "const TIME_HAS_DATA=true;let timeStartBp=1400;"
        "function timeWindowEndBp(){return timeStartBp+20;}"
        "function timeFilterUsesFullExtent(){return false;}"
        + MAP_DOCUMENT_TEMPLATE[start:end]
        + "\nconst feature="
        + json.dumps(feature)
        + ";console.log(JSON.stringify({admission:featureTimeAdmission(feature),"
        "visible:featureInTimeWindow({applies_time_filter:true},feature)}));"
    )
    completed = subprocess.run(
        [node, "-"], input=script, capture_output=True, text=True, check=True
    )
    browser = json.loads(completed.stdout)
    assert browser["admission"] == {"status": "contextual", "window": None}
    assert browser["visible"] is False
