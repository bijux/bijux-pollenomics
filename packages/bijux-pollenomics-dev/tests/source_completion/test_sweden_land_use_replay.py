"""Consequential land-use replay separates scientific and presentation changes."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork import land_use
from bijux_pollenomics.analysis.fieldwork.land_use.synthesis import build_synthesis
from bijux_pollenomics_dev.source_completion import sweden_land_use_replay
from bijux_pollenomics_dev.source_completion.sweden_land_use_replay import (
    OUTPUT_FILES,
    compare_historical,
    semantic_diff,
)
from bijux_pollenomics_dev.source_completion.sweden_land_use_replay import (
    PRODUCT as PRODUCT_DIRECTORY,
)

REPOSITORY = Path(__file__).resolve().parents[4]
PRODUCT = REPOSITORY / "docs/report/countries/sweden/sweden_land_use_synthesis_v66.json"


def _change_path(row: dict[str, object]) -> str:
    """Require the path identity of an emitted semantic change record."""
    path = row["path"]
    assert isinstance(path, str)
    return path


def test_semantic_categories_keep_independent_changes_distinct() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    assert all(
        not items
        for items in semantic_diff(published, published, renderings_equal=True).values()
    )

    changed = deepcopy(published)
    changed["rows"].pop()
    changed["rows"][0]["forest_cover"] = 1.0
    changed["rows"][0]["latitude"] = 55.0
    changed["rows"][0]["quality_class"] = "no_pollen_data"
    changed["context_radius_km"] = 21
    changed["rows"][0]["time_label"] = "reader label only"
    differences = semantic_diff(published, changed, renderings_equal=False)
    assert all(differences.values())
    assert any(
        "forest_cover" in _change_path(row) for row in differences["scientific_result"]
    )
    assert any(
        "quality_class" in _change_path(row)
        for row in differences["admission_or_exclusion"]
    )
    assert any(
        "context_radius_km" in _change_path(row)
        for row in differences["policy_or_weighting"]
    )
    assert any(
        "latitude" in _change_path(row)
        for row in differences["normalized_identity_or_value"]
    )
    assert any("time_label" in _change_path(row) for row in differences["presentation"])

    rendering_only = semantic_diff(published, published, renderings_equal=False)
    assert rendering_only["presentation"] == [
        {
            "path": "serialized_json_csv_or_markdown",
            "before": "published",
            "after": "replay",
        }
    ]
    assert all(
        not rendering_only[key] for key in rendering_only if key != "presentation"
    )


def test_availability_is_a_classified_optional_historical_field() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changed = deepcopy(published)
    changed["rows"][0]["landclim_value_posture"] = (
        "invalid_zero_mass_replaced_with_null"
    )
    differences = semantic_diff(published, changed, renderings_equal=False)
    change = next(
        row
        for row in differences["admission_or_exclusion"]
        if "landclim_value_posture" in _change_path(row)
    )
    assert change["before"] is None
    assert change["after"] == "invalid_zero_mass_replaced_with_null"


def test_proxy_definitions_are_classified_with_historical_absence() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changed = deepcopy(published)
    changed["rows"][0].update(
        source_tree_shrub_cover=33.811908,
        tree_assigned_cover=None,
        tree_assigned_conifers="Abies.alba; Picea; Pinus",
        tree_assigned_broadleaved_trees="Betula",
    )
    differences = semantic_diff(published, changed, renderings_equal=False)
    scientific = differences["scientific_result"]
    assert any("source_tree_shrub_cover" in _change_path(row) for row in scientific)
    assigned = next(
        row for row in scientific if "tree_assigned_cover" in _change_path(row)
    )
    assert assigned["before"] is None and assigned["after"] is None
    assert assigned["before_present"] is False and assigned["after_present"] is True
    assert any(
        "tree_assigned_conifers" in _change_path(row)
        for row in differences["presentation"]
    )


@pytest.mark.parametrize("posture", (None, "unknown"))
def test_invalid_present_availability_does_not_masquerade_as_historical_absence(
    posture: object,
) -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changed = deepcopy(published)
    changed["rows"][0]["landclim_value_posture"] = posture
    with pytest.raises(ValueError, match="Invalid LandClim value posture"):
        semantic_diff(published, changed, renderings_equal=True)


def test_new_unclassified_product_field_refuses_semantic_replay() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changed = deepcopy(published)
    changed["rows"][0]["unreviewed_measure"] = 1
    with pytest.raises(ValueError, match="Unclassified rows"):
        semantic_diff(published, changed, renderings_equal=True)


def test_qualified_sead_schema_compares_with_original_historical_product() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    assert published["schema_version"] == "sweden-land-use-synthesis.v2"
    assert not any(semantic_diff(published, published, renderings_equal=True).values())
    qualified = deepcopy(published)
    qualified["schema_version"] = "sweden-land-use-synthesis.v3"
    qualified["sead_excluded_groups"] = [
        {
            "record_id": "source:1",
            "site_uuid": None,
            "status": "refused",
            "reason": "conflicting_temporal_bounds",
        }
    ]
    for row in qualified["rows"]:
        row.update(dict.fromkeys(sweden_land_use_replay.SEAD_ACCOUNTING_FIELDS, 0))
    qualified["rows"][0]["sead_refused_temporal_group_count_20km"] = 1
    changes = semantic_diff(published, qualified, renderings_equal=False)
    assert any(
        "schema_version" in _change_path(row) for row in changes["policy_or_weighting"]
    )
    assert any(
        "sead_excluded_groups" in _change_path(row)
        for row in changes["admission_or_exclusion"]
    )
    assert any(
        "sead_refused_temporal_group_count_20km" in _change_path(row)
        for row in changes["admission_or_exclusion"]
    )


def test_schema_versions_refuse_unclassified_or_invalid_sead_accounting() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    disguised = deepcopy(published)
    disguised["sead_excluded_groups"] = []
    with pytest.raises(ValueError, match="Historical SEAD schema"):
        semantic_diff(published, disguised, renderings_equal=True)
    qualified = deepcopy(published)
    qualified["schema_version"] = "sweden-land-use-synthesis.v3"
    qualified["sead_excluded_groups"] = []
    with pytest.raises(ValueError, match="row accounting"):
        semantic_diff(published, qualified, renderings_equal=True)
    for row in qualified["rows"]:
        row.update(dict.fromkeys(sweden_land_use_replay.SEAD_ACCOUNTING_FIELDS, 0))
    qualified["rows"][0]["sead_refused_temporal_group_count_20km"] = False
    with pytest.raises(ValueError, match="row accounting"):
        semantic_diff(published, qualified, renderings_equal=True)


@pytest.mark.parametrize("version", [None, "sweden-land-use-synthesis.v999", []])
def test_unknown_synthesis_schema_cannot_admit_unchecked_sead_fields(
    version: object,
) -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changed = deepcopy(published)
    changed["schema_version"] = version
    changed["sead_excluded_groups"] = [None]
    changed["rows"][0]["sead_refused_temporal_group_count_20km"] = -1
    with pytest.raises(
        ValueError, match="Unsupported Sweden land-use synthesis schema"
    ):
        semantic_diff(published, changed, renderings_equal=True)


@pytest.mark.parametrize(
    "item",
    [
        None,
        {},
        {"record_id": None, "site_uuid": None, "status": "admitted", "reason": None},
        {
            "record_id": None,
            "site_uuid": None,
            "status": "malformed",
            "reason": "other",
        },
    ],
)
def test_qualified_schema_refuses_malformed_exclusions(item: object) -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changed = deepcopy(published)
    changed["schema_version"] = "sweden-land-use-synthesis.v3"
    changed["sead_excluded_groups"] = [item]
    for row in changed["rows"]:
        row.update(dict.fromkeys(sweden_land_use_replay.SEAD_ACCOUNTING_FIELDS, 0))
    with pytest.raises(ValueError, match="exclusion inventory is invalid"):
        semantic_diff(published, changed, renderings_equal=True)


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        ("refused", None),
        ("contextual", None),
        ("absent", None),
        ("malformed", "source_properties_unavailable"),
        ("source_identity_refused", "source_identity_mismatch"),
        ("source_identity_refused", "source_reference_unavailable"),
    ],
)
def test_qualified_schema_accepts_supported_unknown_dispositions(
    status: str, reason: str | None
) -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changed = deepcopy(published)
    changed["schema_version"] = "sweden-land-use-synthesis.v3"
    changed["sead_excluded_groups"] = [
        {"record_id": None, "site_uuid": None, "status": status, "reason": reason}
    ]
    for row in changed["rows"]:
        row.update(dict.fromkeys(sweden_land_use_replay.SEAD_ACCOUNTING_FIELDS, 0))
    changes = semantic_diff(published, changed, renderings_equal=True)
    assert any(
        "sead_excluded_groups" in _change_path(row)
        for row in changes["admission_or_exclusion"]
    )


def test_real_current_synthesis_can_be_read_against_historical_v66() -> None:
    source = json.loads(
        (
            REPOSITORY
            / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
        ).read_text()
    )
    grid = [
        x
        for x in source["features"]
        if x["properties"].get("record_id") == "937075:830:0-100-bp"
    ]
    assert len(grid) == 1
    target = land_use._Target(
        "Boundary",
        "Boundary",
        56.5,
        14.5,
        "archaeological_wetland_context",
        "included",
        "fixture",
        "fixture",
    )
    payload = build_synthesis(
        context_root=Path("/unused"),
        lake_report=SimpleNamespace(assessments=()),
        human_localities=(),
        animal_localities=(),
        load_features=lambda path: grid if "landclim" in str(path) else [],
        synthesis_targets=lambda _: (target,),
        target_landclim_features=land_use._target_landclim_features,
        target_row=land_use._target_row,
        overlapping_geojson_context=land_use._overlapping_geojson_context,
        overlapping_human_context=lambda **_: {"locality_count": 0, "sample_count": 0},
        overlapping_animal_context=lambda **_: {"locality_count": 0, "sample_count": 0},
        number=land_use._number,
        cross_proxy_posture=land_use._cross_proxy_posture,
        dataset_id="937075",
        context_radius_km=20,
    )
    assert payload["schema_version"] == "sweden-land-use-synthesis.v3"
    assert not any(semantic_diff(payload, payload, renderings_equal=True).values())
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    changes = semantic_diff(published, payload, renderings_equal=False)
    assert any(
        "schema_version" in _change_path(row) for row in changes["policy_or_weighting"]
    )


def test_real_named_lake_revision_explains_membership_change(tmp_path: Path) -> None:
    comparison = compare_historical(REPOSITORY, "0a3a42ad", tmp_path)
    assert comparison["direct_source_paths_changed"] == []
    assert comparison["baseline_target_count"] == 2
    assert comparison["current_target_count"] == 6
    assert comparison["baseline_time_row_count"] == 50
    assert comparison["current_time_row_count"] == 150
    assert comparison["change_counts"] == {
        "source_membership": 106,
        "normalized_identity_or_value": 0,
        "policy_or_weighting": 1,
        "admission_or_exclusion": 1,
        "scientific_result": 0,
        "presentation": 0,
    }
    changed_policy_paths = comparison["land_use_policy_paths_changed"]
    assert isinstance(changed_policy_paths, list)
    assert all(isinstance(path, str) for path in changed_policy_paths)
    assert any(path.endswith("/targets.py") for path in changed_policy_paths)


def test_vegetation_change_is_retained_in_historical_policy_provenance(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_dev.source_completion.land_use.historical_comparison import (
        POLICY_ROOT,
    )

    repository = tmp_path / "repository"
    repository.mkdir()

    def git(*arguments: str) -> str:
        return subprocess.run(
            ["git", "-C", str(repository), *arguments],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    git("init", "-q")
    destination = repository / PRODUCT_DIRECTORY
    destination.mkdir(parents=True)
    for name in OUTPUT_FILES:
        shutil.copyfile(REPOSITORY / PRODUCT_DIRECTORY / name, destination / name)
    vegetation = repository / POLICY_ROOT / "vegetation.py"
    vegetation.parent.mkdir(parents=True)
    shutil.copyfile(REPOSITORY / POLICY_ROOT / "vegetation.py", vegetation)
    git("add", "docs", "packages")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        "baseline",
    )
    baseline = git("rev-parse", "HEAD")
    vegetation.write_text(
        vegetation.read_text(encoding="utf-8") + "\n# changed vegetation policy\n",
        encoding="utf-8",
    )
    git("add", "packages")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        "change vegetation",
    )
    output = tmp_path / "comparison"
    output.mkdir()
    report = compare_historical(repository, baseline, output)
    assert report["land_use_policy_paths_changed"] == [
        (POLICY_ROOT / "vegetation.py").as_posix()
    ]
    assert report["baseline_product_sha256"] == report["current_product_sha256"]


def test_replay_receipt_binds_current_vegetation_policy_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.land_use.historical_comparison import (
        POLICY_ROOT,
    )

    repository = tmp_path / "repository"
    product = repository / PRODUCT_DIRECTORY
    product.mkdir(parents=True)
    for name in (*OUTPUT_FILES, *sweden_land_use_replay.UPSTREAM_FILES):
        shutil.copyfile(REPOSITORY / PRODUCT_DIRECTORY / name, product / name)
    shutil.copytree(REPOSITORY / POLICY_ROOT, repository / POLICY_ROOT)
    for path in sweden_land_use_replay.SOURCE_FILES:
        target = repository / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"fixture source\n")

    def generate_country_report(**kwargs: object) -> None:
        output = kwargs["output_dir"]
        assert isinstance(output, Path)
        shutil.copytree(product, output)

    monkeypatch.setattr(
        sweden_land_use_replay, "generate_country_report", generate_country_report
    )
    before = sweden_land_use_replay.replay(repository, tmp_path / "before")
    vegetation = repository / POLICY_ROOT / "vegetation.py"
    vegetation.write_text(
        vegetation.read_text(encoding="utf-8") + "\n# changed vegetation policy\n",
        encoding="utf-8",
    )
    after = sweden_land_use_replay.replay(repository, tmp_path / "after")
    vegetation_path = (POLICY_ROOT / "vegetation.py").as_posix()
    before_rows, after_rows = before["policy_files"], after["policy_files"]
    assert isinstance(before_rows, list) and isinstance(after_rows, list)
    before_policy = {row["path"]: row["sha256"] for row in before_rows}
    after_policy = {row["path"]: row["sha256"] for row in after_rows}
    assert before_policy.keys() == after_policy.keys()
    assert before_policy[vegetation_path] != after_policy[vegetation_path]
    assert {
        key for key in before_policy if before_policy[key] != after_policy[key]
    } == {vegetation_path}


def test_registry_keyed_replay_keeps_same_name_lakes_distinct() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    candidate = deepcopy(published)
    decision = candidate["target_decisions"][0]
    duplicate = deepcopy(decision)
    decision["registry_id"] = "SE-A"
    duplicate["registry_id"] = "SE-B"
    candidate["target_decisions"].append(duplicate)
    first = candidate["rows"][0]
    second = deepcopy(first)
    first["registry_id"] = "SE-A"
    second["registry_id"] = "SE-B"
    candidate["rows"].append(second)
    changes = semantic_diff(published, candidate, renderings_equal=False)
    assert any("SE-A" in _change_path(item) for item in changes["source_membership"])
    assert any("SE-B" in _change_path(item) for item in changes["source_membership"])


def test_registry_keyed_replay_rejects_ambiguous_source_identity() -> None:
    published = json.loads(PRODUCT.read_text(encoding="utf-8"))
    candidate = deepcopy(published)
    candidate["rows"][0]["registry_id"] = " SE-A"
    with pytest.raises(ValueError, match="Invalid SVAR registry identity"):
        semantic_diff(published, candidate, renderings_equal=False)
