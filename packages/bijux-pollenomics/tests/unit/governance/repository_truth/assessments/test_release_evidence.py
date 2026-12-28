from __future__ import annotations

import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics.governance import (
    build_repository_credibility_dashboard,
    build_repository_final_release_refusal,
)
from bijux_pollenomics.reporting.map_document.render import write_static_map_document
from bijux_pollenomics.reporting.map_document.static_assets import (
    write_static_atlas_assets,
)
from bijux_pollenomics.reporting.map_document.static_assets.asset_inventory import (
    normalize_asset_inventory,
)
from bijux_pollenomics.reporting.scope_policy import resolve_map_scope_policy
from tests.support.repository import REPOSITORY_ROOT

_REPORT = REPOSITORY_ROOT / "docs" / "report"
_SAMPLE = "animal_sample_database_review.json"
_SEAD = "repository_sead_legibility_review.json"


def _payload(name: str) -> dict[str, Any]:
    return json.loads((_REPORT / name).read_bytes())


def _write(root: Path, name: str, value: object) -> None:
    (root / name).write_text(json.dumps(value), encoding="utf-8")


def _assessment(
    root: Path, data_root: Path = REPOSITORY_ROOT / "data"
) -> dict[str, Any]:
    return build_repository_final_release_refusal(
        data_root=data_root,
        docs_root=REPOSITORY_ROOT / "docs",
        report_root=root,
    )


def _row(payload: dict[str, Any], name: str) -> dict[str, Any]:
    return next(item for item in payload["rows"] if item["dimension_key"] == name)


@pytest.mark.parametrize(
    "mutate_sample,mutate_sead", [(True, False), (False, True), (True, True)]
)
def test_actual_assessments_cannot_reward_malformed_inputs(
    tmp_path: Path, mutate_sample: bool, mutate_sead: bool
) -> None:
    sample, sead = _payload(_SAMPLE), _payload(_SEAD)
    _write(tmp_path, _SAMPLE, sample)
    _write(tmp_path, _SEAD, sead)
    baseline = _assessment(tmp_path)
    assert _row(baseline, "data_recovery")["evidence_status"] == "refused"
    assert _row(baseline, "sead_treatment")["evidence_status"] == "refused"
    if mutate_sample:
        sample["region_agnostic_contract_ready"] = "false"
    if mutate_sead:
        sead["comparability_posture_counts"] = {"unknown_status": 0}
    _write(tmp_path, _SAMPLE, sample)
    _write(tmp_path, _SEAD, sead)

    result = _assessment(tmp_path)
    assert _row(result, "data_recovery")["evidence_status"] == (
        "invalid" if mutate_sample else "refused"
    )
    assert _row(result, "sead_treatment")["evidence_status"] == (
        "invalid" if mutate_sead else "refused"
    )
    assert {"data_recovery", "sead_treatment"} <= set(result["blocking_dimensions"])
    assert result["publication_policy_hold"]["active"] is True
    assert result["final_release_language_allowed"] is False


def test_credibility_score_declines_with_weaker_or_missing_evidence(
    tmp_path: Path,
) -> None:
    review = _payload(_SAMPLE)
    review["region_agnostic_contract_ready"] = True
    review["blockers"] = []
    results = []
    for value in (True, False, "false", None):
        if value is None:
            (tmp_path / _SAMPLE).unlink()
        else:
            review["region_agnostic_contract_ready"] = value
            _write(tmp_path, _SAMPLE, review)
        result = build_repository_credibility_dashboard(
            data_root=REPOSITORY_ROOT / "data",
            docs_root=REPOSITORY_ROOT / "docs",
            report_root=tmp_path,
        )
        results.append(result)
    assert [_row(result, "extraction_completeness")["score"] for result in results] == [
        4,
        2,
        0,
        0,
    ]
    assert [result["average_score"] for result in results] == sorted(
        (result["average_score"] for result in results), reverse=True
    )


@pytest.mark.parametrize("count", [-1, 4.5, True, None])
def test_declared_animal_population_needs_nonnegative_integral_counts(
    tmp_path: Path, count: object
) -> None:
    review = _payload(_SAMPLE)
    review["counts"]["mapped_sample_count"] = count
    _write(tmp_path, _SAMPLE, review)
    assert _row(_assessment(tmp_path), "data_recovery")["evidence_status"] == "invalid"


def test_empty_missing_and_malformed_reviews_have_distinct_outcomes(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "data"
    assert (
        _row(_assessment(tmp_path, data_root), "sead_treatment")["evidence_status"]
        == "unavailable"
    )
    (data_root / "sead/review").mkdir(parents=True)
    _write(
        data_root,
        "sead/review/temporal_review.json",
        {
            "schema_version": "sead-temporal-review.v2",
            "row_count": 0,
            "rows": [],
            "comparability_posture_counts": {},
        },
    )
    empty = _row(_assessment(tmp_path, data_root), "sead_treatment")
    assert empty["evidence_status"] == "unavailable"
    assert "no rows" in empty["finding"]
    (tmp_path / _SEAD).write_text("{", encoding="utf-8")
    invalid = _row(_assessment(tmp_path, data_root), "sead_treatment")
    assert invalid["evidence_status"] == "invalid"
    assert "JSON" in invalid["finding"]


def test_equal_total_stale_sead_summary_cannot_hide_unresolved_rows(
    tmp_path: Path,
) -> None:
    review = _payload(_SEAD)
    review["comparability_posture_counts"] = {"numeric_interval": review["row_count"]}
    _write(tmp_path, _SEAD, review)
    result = _assessment(tmp_path)
    assert _row(result, "sead_treatment")["evidence_status"] == "invalid"
    assert "sead/review/temporal_review.json" in result["data_evidence_sha256"]


def _write_map_evidence(root: Path) -> None:
    layers = [
        {
            "key": "controlled",
            "label": "Controlled point",
            "features": [{"record_id": "point-1", "latitude": 55.0, "longitude": 13.0}],
        }
    ]
    for name in (
        "world/world",
        "regions/europe-plus/europe-plus",
        "regions/nordic/nordic",
    ):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("_bundle.json", "_summary.json"):
            shutil.copyfile(_REPORT / (name + suffix), root / (name + suffix))
        assets = write_static_atlas_assets(
            target.parent,
            slug=target.name,
            version="v66",
            point_layers=layers,
            polygon_layers=[],
        )
        write_static_map_document(
            target.with_name(target.name + "_map.html"),
            "Controlled readiness map",
            "v66",
            "2026-09-29",
            ("Sweden",),
            resolve_map_scope_policy(None),
            layers,
            [],
            ".",
            assets,
        )


def test_scope_artifacts_are_bound_to_the_retained_map_build(tmp_path: Path) -> None:
    _write_map_evidence(tmp_path)
    valid = _assessment(tmp_path)
    assert _row(valid, "map_scope")["evidence_status"] == "supported"
    assert "world/world_map_assets.json" in valid["report_evidence_sha256"]

    name = "world/world_map_assets.json"
    stale = json.loads((tmp_path / name).read_bytes())
    valid_manifest = dict(stale)
    stale["version"] = "wrong_release"
    _write(tmp_path, name, stale)
    assert _row(_assessment(tmp_path), "map_scope")["evidence_status"] == "invalid"
    _write(tmp_path, name, valid_manifest)
    (tmp_path / "world/world_map.html").write_text("", encoding="utf-8")
    assert _row(_assessment(tmp_path), "map_scope")["evidence_status"] == "invalid"


def test_geography_refuses_empty_onboarding_contract(tmp_path: Path) -> None:
    geography = "publication_country_onboarding_contract.json"
    (tmp_path / geography).write_text("", encoding="utf-8")
    assert (
        _row(_assessment(tmp_path), "geographic_extensibility")["evidence_status"]
        == "invalid"
    )


def test_policy_hold_is_independent_of_all_supported_dimensions(tmp_path: Path) -> None:
    for name in (
        "animal_temporal_comparison_review.json",
        "animal_sample_chronology_review.json",
        "report_narrative_quality_review.json",
        "publication_country_onboarding_contract.json",
        "publication_geography_registry.json",
        "publication_geography_subset_validation.json",
    ):
        shutil.copyfile(_REPORT / name, tmp_path / name)
    _write_map_evidence(tmp_path)
    review = _payload(_SAMPLE)
    review.update(region_agnostic_contract_ready=True, blockers=[])
    _write(tmp_path, _SAMPLE, review)
    data_root = tmp_path / "data"
    (data_root / "sead/review").mkdir(parents=True)
    _write(
        data_root,
        "sead/review/temporal_review.json",
        {
            "schema_version": "sead-temporal-review.v2",
            "row_count": 1,
            "rows": [
                {"site_uuid": "controlled", "comparability_posture": "numeric_interval"}
            ],
            "comparability_posture_counts": {"numeric_interval": 1},
        },
    )

    result = _assessment(tmp_path, data_root)
    assert result["blocking_dimensions"] == []
    assert result["publication_policy_hold"]["active"] is True
    assert result["publication_policy_hold"]["required_review"]
    assert result["final_release_language_allowed"] is False


def test_true_extraction_flag_cannot_override_ineligible_population(
    tmp_path: Path,
) -> None:
    review = _payload(_SAMPLE)
    review.update(region_agnostic_contract_ready=True, blockers=[])
    review["counts"].update(
        mapped_sample_count=1,
        papers_with_archived_supplements=0,
        published_atlas_point_count=0,
    )
    _write(tmp_path, _SAMPLE, review)
    assert _row(_assessment(tmp_path), "data_recovery")["evidence_status"] == "invalid"


def test_temporal_aggregates_require_rows_with_declared_owner_and_family(
    tmp_path: Path,
) -> None:
    names = (
        "animal_temporal_comparison_review.json",
        "animal_sample_chronology_review.json",
    )
    for name, rows in zip(names, ("family_rows", "rows"), strict=True):
        review = _payload(name)
        review.update(row_count=1)
        review[rows] = [{}]
        _write(tmp_path, name, review)
    assert (
        _row(_assessment(tmp_path), "temporal_semantics")["evidence_status"]
        == "invalid"
    )


def test_geography_requires_declared_tree_even_when_subset_flags_are_true(
    tmp_path: Path,
) -> None:
    contract = "publication_country_onboarding_contract.json"
    shutil.copyfile(_REPORT / contract, tmp_path / contract)
    registry = "publication_geography_registry.json"
    subsets = "publication_geography_subset_validation.json"
    review = _payload(registry)
    for scope in review["scopes"]:
        if scope["label"] == "Sweden":
            scope["parent_key"] = "country:norway"
        if scope["label"] == "Norway":
            scope["parent_key"] = "country:sweden"
    _write(tmp_path, registry, review)
    review = _payload(subsets)
    for subset in review["rows"]:
        if subset["scope"] == "Sweden":
            subset["parent_scope"] = "Norway"
        if subset["scope"] == "Norway":
            subset["parent_scope"] = "Sweden"
    _write(tmp_path, subsets, review)
    assert (
        _row(_assessment(tmp_path), "geographic_extensibility")["evidence_status"]
        == "invalid"
    )


def test_static_map_rejects_asset_mutation_and_stale_release(tmp_path: Path) -> None:
    _write_map_evidence(tmp_path)
    summary = "published_reports_summary.json"
    release = _payload(summary)
    release["version"] = "stale-release"
    _write(tmp_path, summary, release)
    assert _row(_assessment(tmp_path), "map_scope")["evidence_status"] == "invalid"
    shutil.copyfile(_REPORT / summary, tmp_path / summary)
    manifest = json.loads((tmp_path / "world/world_map_assets.json").read_bytes())
    first_asset = normalize_asset_inventory(manifest["assets"])[0]["path"]
    asserted = tmp_path / "world" / first_asset
    asserted.write_text("", encoding="utf-8")
    assert _row(_assessment(tmp_path), "map_scope")["evidence_status"] == "invalid"


def test_map_descriptor_and_empty_runtime_are_not_proof_of_served_assets(
    tmp_path: Path,
) -> None:
    directory = tmp_path / "world"
    directory.mkdir()
    for name in ("world_bundle.json", "world_summary.json"):
        shutil.copyfile(_REPORT / "world" / name, directory / name)
    fake = {
        "schema_version": "atlas-static-bootstrap.v2",
        "version": "v66",
        "scope_slug": "world",
        "build_id": "atlas-" + "0" * 64,
        "domains": {"nodes": {"record_count": 1}},
        "assets": [],
    }
    _write(directory, "world_map_assets.json", fake)
    (directory / "world_map.html").write_text(
        '<script id="atlas-static-bootstrap" type="application/json">'
        + json.dumps({**fake, "runtime": {}})
        + "</script>",
        encoding="utf-8",
    )
    assert _row(_assessment(tmp_path), "map_scope")["evidence_status"] == "invalid"


@pytest.mark.parametrize(
    "change", ["row_categories", "chronology_postures", "family_postures"]
)
def test_temporal_review_refuses_unknown_vocabularies_even_when_counts_reconcile(
    tmp_path: Path, change: str
) -> None:
    chronology_name = "animal_sample_chronology_review.json"
    comparison_name = "animal_temporal_comparison_review.json"
    chronology, comparison = _payload(chronology_name), _payload(comparison_name)
    if change == "row_categories":
        for field, key in (
            ("chronology_evidence_class", "evidence_counts"),
            ("chronology_normalization_status", "normalization_counts"),
        ):
            sample = chronology["rows"][0]
            chronology[key][sample[field]] -= 1
            sample[field] = "unsupported"
            chronology[key]["unsupported"] = 1
    if change == "chronology_postures":
        chronology["comparability_counts"] = {"unsupported": chronology["row_count"]}
    if change == "family_postures":
        family = comparison["family_rows"][0]
        family["comparability_counts"] = {"unsupported": family["row_count"]}
    _write(tmp_path, chronology_name, chronology)
    _write(tmp_path, comparison_name, comparison)
    assert (
        _row(_assessment(tmp_path), "temporal_semantics")["evidence_status"]
        == "invalid"
    )
