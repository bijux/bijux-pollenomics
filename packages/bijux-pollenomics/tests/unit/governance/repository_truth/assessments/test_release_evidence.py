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


def test_scope_artifacts_are_bound_to_the_retained_map_build(tmp_path: Path) -> None:
    for name in (
        "world/world",
        "regions/europe-plus/europe-plus",
        "regions/nordic/nordic",
    ):
        for suffix in ("_bundle.json", "_map_assets.json", "_map.html"):
            relative = name + suffix
            target = tmp_path / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(_REPORT / relative, target)
    valid = _assessment(tmp_path)
    assert _row(valid, "map_scope")["evidence_status"] == "supported"
    assert "world/world_map_assets.json" in valid["report_evidence_sha256"]

    name = "world/world_map_assets.json"
    stale = _payload(name)
    stale["version"] = "wrong_release"
    _write(tmp_path, name, stale)
    assert _row(_assessment(tmp_path), "map_scope")["evidence_status"] == "invalid"
    shutil.copyfile(_REPORT / name, tmp_path / name)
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
    for scope in (
        "world/world",
        "regions/europe-plus/europe-plus",
        "regions/nordic/nordic",
    ):
        for suffix in ("_bundle.json", "_map_assets.json", "_map.html"):
            relative = scope + suffix
            target = tmp_path / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(_REPORT / relative, target)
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
