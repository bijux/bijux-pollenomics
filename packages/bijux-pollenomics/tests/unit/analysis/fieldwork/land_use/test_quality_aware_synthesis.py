from __future__ import annotations

from copy import deepcopy
import csv
from functools import lru_cache
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork import land_use
from bijux_pollenomics.analysis.fieldwork.land_use.models import _Target
from bijux_pollenomics.analysis.fieldwork.land_use.outputs import write_csv
from bijux_pollenomics.analysis.fieldwork.land_use.synthesis import build_synthesis
from bijux_pollenomics.reporting.modeled_context.metric_families import (
    PANGAEA_METRIC_KEYS,
)
from tests.support.repository import REPOSITORY_ROOT
from tests.unit.analysis.fieldwork.payload_views import require_mapping, require_rows


@lru_cache(maxsize=1)
def _source_features() -> list[dict[str, object]]:
    path = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def _feature(*, quality_class: str, time_start_bp: int) -> dict[str, object]:
    source = next(
        item
        for item in _source_features()
        if item["properties"].get("record_id")
        == {
            0: "937075:1336:0-100-bp",
            100: "937075:1336:100-350-bp",
            350: "937075:1336:350-700-bp",
        }[time_start_bp]
    )
    feature = deepcopy(source)
    properties = feature["properties"]
    properties["quality_class"] = quality_class
    properties["reconstruction_values"] = {
        **dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0),
        "Pinus": 100.0,
        "TBE1": 100.0,
        "ET": 100.0,
    }
    properties["standard_errors"] = dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0)
    return feature


def _build(features: list[dict[str, object]]) -> dict[str, object]:
    target = _Target(
        requested_name="Lake",
        registry_name="Lake",
        latitude=56.0,
        longitude=13.0,
        target_class="registered_lake",
        lake_decision="include_lake_review",
        decision_reason="Governed.",
        coordinate_source="Registry.",
    )
    return build_synthesis(
        context_root=Path("/unused"),
        lake_report=SimpleNamespace(assessments=()),
        human_localities=(),
        animal_localities=(),
        load_features=lambda path: features if "landclim" in str(path) else [],
        synthesis_targets=lambda report: (target,),
        target_landclim_features=lambda selected, rows: rows,
        target_row=lambda *args, **kwargs: {
            "landclim_coverage_posture": "covered_by_governed_grid"
        },
        overlapping_geojson_context=lambda **kwargs: {
            "record_count": 1,
            "locality_count": 1,
            "unresolved_site_group_count": 0,
            "refused_temporal_group_count": 0,
            "contextual_temporal_group_count": 0,
            "refused_source_group_count": 0,
        },
        overlapping_human_context=lambda **kwargs: {
            "sample_count": 2,
            "locality_count": 1,
        },
        overlapping_animal_context=lambda **kwargs: {
            "sample_count": 3,
            "locality_count": 1,
        },
        number=lambda value: round(float(value), 6),
        cross_proxy_posture=lambda **kwargs: "pollen_archaeology_human_animal_context",
        dataset_id="937075",
        context_radius_km=20,
    )


def test_no_pollen_quality_retains_chronology_and_nulls_every_modeled_value() -> None:
    payload = _build([_feature(quality_class="no_pollen_data", time_start_bp=100)])

    row = payload["rows"][0]  # type: ignore[index]
    assert row["quality_class"] == "no_pollen_data"
    assert row["time_start_bp"] == 100
    assert row["time_end_bp"] == 350
    assert (
        row["landclim_value_posture"]
        == "unavailable_source_placeholders_replaced_with_null"
    )
    assert all(
        row[key] is None
        for key in (
            "forest_cover",
            "source_tree_shrub_cover",
            "tree_assigned_cover",
            "evergreen_tree_cover",
            "summergreen_tree_cover",
            "open_land_cover",
            "agricultural_land_cover",
            "grassland_cover",
            "cereal_type_pollen_cover",
            "rye_pollen_cover",
        )
    )
    assert row["cross_proxy_posture"] == "archaeology_human_animal_context"


@pytest.mark.parametrize("quality_class", ("high", "low"))
def test_available_quality_preserves_legitimate_zeroes(quality_class: str) -> None:
    payload = _build([_feature(quality_class=quality_class, time_start_bp=0)])
    row = require_rows(payload["rows"])[0]
    assert row["quality_class"] == quality_class
    assert row["landclim_value_posture"] == "available"
    assert row["forest_cover"] == 100.0
    assert row["source_tree_shrub_cover"] == 100.0
    assert row["tree_assigned_cover"] == 100.0
    assert row["open_land_cover"] == 0.0
    assert row["cereal_type_pollen_cover"] == 0.0
    assert row["cross_proxy_posture"] == "pollen_archaeology_human_animal_context"


@pytest.mark.parametrize("value", [None, True, float("nan"), float("inf"), "0"])
def test_numeric_display_refuses_missing_or_invalid_instead_of_zero(
    value: object,
) -> None:
    with pytest.raises(ValueError, match="finite number"):
        land_use._number(value)
    assert land_use._number(0) == 0.0


def test_zero_taxon_mass_is_not_available_even_with_low_quality() -> None:
    feature = _feature(quality_class="low", time_start_bp=350)
    properties = require_mapping(feature["properties"])
    properties["record_id"] = "937075:1336:350-700-bp"
    properties["time_end_bp"] = 700
    properties["reconstruction_values"] = dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0)
    row = require_rows(_build([feature])["rows"])[0]
    assert row["landclim_record_id"] == "937075:1336:350-700-bp"
    assert (row["time_start_bp"], row["time_end_bp"], row["quality_class"]) == (
        350,
        700,
        "low",
    )
    assert row["landclim_value_posture"] == "invalid_zero_mass_replaced_with_null"
    assert all(
        row[key] is None
        for key in (
            "forest_cover",
            "source_tree_shrub_cover",
            "tree_assigned_cover",
            "open_land_cover",
            "agricultural_land_cover",
        )
    )
    assert row["cross_proxy_posture"] == "archaeology_human_animal_context"
    assert "zero" in row["cereal_interpretation_posture"].lower()


def test_synthesis_exports_separate_unrounded_vegetation_proxies(
    tmp_path: Path,
) -> None:
    feature = _feature(quality_class="high", time_start_bp=0)
    properties = require_mapping(feature["properties"])
    values = require_mapping(properties["reconstruction_values"])
    values.update(
        {
            "ET": 50.0,
            "ST": 50.0,
            "TBE1": 50.0,
            "IBS": 50.0,
            "Pinus": 49.9999996,
            "Corylus.avellana": 50.0000004,
        }
    )
    payload = _build([feature])
    row = require_rows(payload["rows"])[0]
    assert row["forest_cover"] == 100.0
    assert row["source_tree_shrub_cover"] == 100.0
    assert row["tree_assigned_cover"] == 49.9999996
    assert "Pinus" in row["tree_assigned_conifers"]
    assert "Betula" in row["tree_assigned_broadleaved_trees"]
    assert "Corylus" not in row["tree_assigned_broadleaved_trees"]
    methodology = require_mapping(payload["methodology"])
    assert "tall-shrub" in methodology["land_cover_rule"]
    exported = tmp_path / "synthesis.csv"
    write_csv(exported, payload)
    with exported.open(newline="", encoding="utf-8") as handle:
        [csv_row] = list(csv.DictReader(handle))
    assert float(csv_row["tree_assigned_cover"]) == 49.9999996
    assert "Pinus" in csv_row["tree_assigned_conifers"]
    assert (
        json.loads(json.dumps(payload))["rows"][0]["tree_assigned_cover"] == 49.9999996
    )


def test_public_synthesis_refuses_non_native_zero_taxa(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import numpy as np

    from bijux_pollenomics.analysis.fieldwork import land_use

    feature = _feature(quality_class="low", time_start_bp=350)
    properties = require_mapping(feature["properties"])
    properties["reconstruction_values"] = dict.fromkeys(
        PANGAEA_METRIC_KEYS, np.float64(0)
    )
    target = _Target(
        requested_name="Lake",
        registry_name="Lake",
        latitude=56.0,
        longitude=13.0,
        target_class="registered_lake",
        lake_decision="include_lake_review",
        decision_reason="Governed.",
        coordinate_source="Registry.",
    )
    monkeypatch.setattr(
        land_use,
        "_load_features",
        lambda path: [feature] if "landclim" in str(path) else [],
    )
    monkeypatch.setattr(land_use, "_synthesis_targets", lambda report: (target,))
    monkeypatch.setattr(
        land_use, "_target_landclim_features", lambda target, rows: rows
    )
    monkeypatch.setattr(land_use, "_target_row", lambda *args, **kwargs: {})
    monkeypatch.setattr(land_use, "named_registry_details", lambda path: None)
    with pytest.raises(ValueError, match="LandClim taxon"):
        land_use.build_sweden_land_use_synthesis(
            context_root=tmp_path,
            lake_report=SimpleNamespace(assessments=()),
            human_localities=(),
            animal_localities=(),
        )


def test_zero_taxon_mass_with_nonzero_aggregate_is_refused() -> None:
    feature = _feature(quality_class="low", time_start_bp=350)
    properties = require_mapping(feature["properties"])
    properties["reconstruction_values"] = {
        **dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0),
        "ET": 1.0,
        "TBE1": 1.0,
    }
    with pytest.raises(ValueError, match="inconsistent aggregate"):
        _build([feature])


def test_missing_taxon_axis_is_not_treated_as_an_available_zero() -> None:
    feature = _feature(quality_class="low", time_start_bp=350)
    properties = require_mapping(feature["properties"])
    values = require_mapping(properties["reconstruction_values"])
    del values["Pinus"]
    with pytest.raises(ValueError, match="estimate metric keys differ"):
        _build([feature])


def test_legacy_cereal_keys_mean_reconstructed_vegetation() -> None:
    feature = _feature(quality_class="high", time_start_bp=0)
    properties = require_mapping(feature["properties"])
    values = require_mapping(properties["reconstruction_values"])
    values.update({"Cerealia.t": 3.25, "Secale": 1.5, "Pinus": 95.25})
    payload = _build([feature])
    row = require_rows(payload["rows"])[0]
    assert payload["schema_version"] == "sweden-land-use-synthesis.v3"
    assert row["cereal_type_pollen_cover"] == 3.25
    assert row["rye_pollen_cover"] == 1.5
    assert "reconstructed vegetation cover" in row["cereal_interpretation_posture"]
    methodology = require_mapping(payload["methodology"])
    assert "reconstructed vegetation cover" in methodology["cereal_rule"]
    assert "not pollen percentages" in methodology["cereal_rule"]


@pytest.mark.parametrize("missing_value", (None, False, float("nan")))
def test_available_quality_refuses_missing_or_nonfinite_modeled_values(
    missing_value: object,
) -> None:
    feature = _feature(quality_class="high", time_start_bp=0)
    properties = require_mapping(feature["properties"])
    reconstruction_values = require_mapping(properties["reconstruction_values"])
    reconstruction_values["OL"] = missing_value

    with pytest.raises(ValueError, match="OL estimate must be a finite number"):
        _build([feature])


def test_rows_are_ordered_oldest_to_present_with_explicit_interval_semantics() -> None:
    payload = _build(
        [
            _feature(quality_class="high", time_start_bp=0),
            _feature(quality_class="low", time_start_bp=100),
        ]
    )

    assert payload["temporal_direction"] == "oldest_to_present"
    assert payload["interval_semantics"] == "[younger_bp, older_bp]"
    assert [row["time_start_bp"] for row in require_rows(payload["rows"])] == [100, 0]
