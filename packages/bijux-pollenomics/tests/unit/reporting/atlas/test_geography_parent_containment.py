"""Keep publication scopes within an existing path to the world scope."""

from dataclasses import replace
from pathlib import Path

import pytest

from bijux_pollenomics.reporting import geography
from bijux_pollenomics.reporting.bundles import published_reports
from bijux_pollenomics.reporting.bundles.paths import build_atlas_bundle_paths
from bijux_pollenomics.reporting.bundles.published_reports import (
    _require_valid_geography_subsets,
)
from bijux_pollenomics.reporting.bundles.report_partitions.planning import (
    build_report_partition_plan,
)
from bijux_pollenomics.reporting.geography import (
    _validate_geography_plan,
    build_published_geography_plan,
)
from bijux_pollenomics.reporting.models import MultiCountryMapReport


def test_geography_plan_preserves_scope_containment() -> None:
    for countries, expected_parent in (
        (("Sweden", "Iceland"), "world"),
        (("Sweden", "Iceland", "Germany"), "world"),
        (("Iceland",), "world"),
        (("Sweden", "Norway"), "europe_plus"),
        (("Sweden", "Norway", "Finland", "Denmark"), "europe_plus"),
    ):
        plan = build_published_geography_plan(countries)
        scopes = {scope.key: scope for scope in plan.all_scopes()}
        assert scopes["nordic"].parent_key == expected_parent
        assert scopes["nordic"].countries == tuple(
            country for country in countries if country != "Germany"
        )
        if "europe_plus" in scopes:
            assert "Iceland" not in scopes["europe_plus"].countries
        rows = []
        for scope in (*plan.regional_scopes, *plan.country_scopes):
            assert scope.parent_key is not None
            parent = scopes[scope.parent_key]
            assert set(scope.countries) <= set(parent.countries)
            rows.append(
                {
                    "scope": scope.label,
                    "country_subset_ok": True,
                    "animal_subset_ok": True,
                    "human_subset_ok": True,
                }
            )
            visited = {scope.key}
            while parent.key != "world":
                assert parent.key not in visited
                visited.add(parent.key)
                assert parent.parent_key is not None
                parent = scopes[parent.parent_key]
        _require_valid_geography_subsets(rows)
        partition_plan = build_report_partition_plan(countries)
        planned = {scope.key: scope for scope in partition_plan.geography.all_scopes()}
        assert planned["nordic"].parent_key == expected_parent
    with pytest.raises(ValueError, match="subset"):
        _require_valid_geography_subsets(
            [{"scope": "Nordic", "country_subset_ok": False}]
        )


def test_geography_plan_refuses_missing_cyclic_and_noncontaining_parents() -> None:
    plan = build_published_geography_plan(("Sweden", "Norway", "Germany"))
    europe, nordic = plan.regional_scopes
    for changed in (
        replace(nordic, parent_key="missing"),
        replace(nordic, parent_key="nordic"),
        replace(nordic, countries=("Iceland",)),
        replace(nordic, key=europe.key),
    ):
        with pytest.raises(ValueError):
            _validate_geography_plan(replace(plan, regional_scopes=(europe, changed)))
    cycle = replace(europe, countries=nordic.countries, parent_key="nordic")
    with pytest.raises(ValueError, match="cyclic"):
        _validate_geography_plan(replace(plan, regional_scopes=(cycle, nordic)))
    with pytest.raises(ValueError, match="invalid scope identities"):
        _validate_geography_plan(
            replace(plan, world_scope=replace(plan.world_scope, kind="country"))
        )


def test_partition_planning_refuses_a_missing_parent_before_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        geography, "geographic_parent_scope", lambda *_a, **_kw: "missing"
    )
    with pytest.raises(ValueError, match="parent does not exist"):
        build_report_partition_plan(("Sweden", "Iceland"))


def test_nordic_subset_row_checks_actual_report_membership(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    plan = build_published_geography_plan(("Sweden", "Iceland", "Germany"))
    nordic = next(scope for scope in plan.regional_scopes if scope.key == "nordic")
    report = MultiCountryMapReport(
        title="test",
        slug="test",
        version="test",
        generated_on="test",
        countries=plan.world_scope.countries,
        country_sample_counts={},
        total_unique_samples=0,
        output_dir=tmp_path,
    )
    monkeypatch.setattr(
        published_reports, "_load_human_sample_ids", lambda *_a, **_k: {"human"}
    )
    monkeypatch.setattr(
        published_reports, "_load_animal_evidence_ids", lambda *_a, **_k: {"animal"}
    )
    row = published_reports._build_subset_validation_row(
        output_root=tmp_path,
        scope=nordic,
        parent_scope=plan.world_scope,
        parent_report=report,
        country_report=None,
        scope_report=report,
        build_atlas_bundle_paths_fn=build_atlas_bundle_paths,
    )
    _require_valid_geography_subsets([row])
    europe = next(scope for scope in plan.regional_scopes if scope.key == "europe_plus")
    row = published_reports._build_subset_validation_row(
        output_root=tmp_path,
        scope=nordic,
        parent_scope=europe,
        parent_report=report,
        country_report=None,
        scope_report=report,
        build_atlas_bundle_paths_fn=build_atlas_bundle_paths,
    )
    with pytest.raises(ValueError, match="subset"):
        _require_valid_geography_subsets([row])
