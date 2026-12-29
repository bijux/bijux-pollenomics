from __future__ import annotations

from copy import deepcopy
import csv
from functools import cache
import hashlib
from io import TextIOWrapper
import json
from typing import Any, cast
from zipfile import ZipFile

import pytest

from bijux_pollenomics.reporting.context.polygons import build_external_polygon_layer
from bijux_pollenomics.reporting.modeled_context import (
    ModeledContextContractError,
    build_modeled_context_manifest,
)
from bijux_pollenomics.reporting.modeled_context.contracts import (
    GITHUMBI_METHOD_DOI,
    PANGAEA_COUNTRY_CELL_COUNTS,
    PANGAEA_DATASET_DOI,
    PANGAEA_WINDOWS_PRESENT_TO_OLDEST,
)
from bijux_pollenomics.reporting.modeled_context.metric_families import (
    PANGAEA_METRIC_KEYS,
)
from bijux_pollenomics.reporting.modeled_context.source_grid import (
    PANGAEA_NORDIC_GRID_CENTERS,
)
from bijux_pollenomics.reporting.modeled_context.validation import (
    _geometry_identity,
    _validate_family_closure,
    _validate_metric_pairs,
    expected_quality_inventory,
)
from tests.support.repository import REPOSITORY_ROOT


def _metric_values() -> dict[str, float]:
    values = dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0)
    values.update(
        {"Pinus": 50.0, "Picea": 50.0, "TBE1": 50.0, "TBE2": 50.0, "ET": 100.0}
    )
    return values


@cache
def _source_parent_rows() -> dict[str, list[tuple[str, dict[str, object]]]]:
    source = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    collection = json.loads(source.read_text(encoding="utf-8"))
    found: dict[str, dict[str, dict[str, object]]] = {}
    for row in collection["features"]:
        props = row["properties"]
        if props.get("dataset_id") == "937075":
            found.setdefault(props["country"], {})[props["parent_grid_record_id"]] = (
                row["geometry"]
            )
    return {country: sorted(parents.items()) for country, parents in found.items()}


def _complete_layer() -> dict[str, object]:
    features: list[dict[str, object]] = []
    parent_rows: list[tuple[str, str, int, dict[str, object]]] = []
    for country, count in PANGAEA_COUNTRY_CELL_COUNTS.items():
        source_parents = _source_parent_rows()[country]
        assert len(source_parents) == count
        for country_index, (parent_id, geometry) in enumerate(source_parents):
            parent_rows.append(
                (
                    parent_id,
                    country,
                    country_index,
                    geometry,
                )
            )
    expected_quality = expected_quality_inventory()
    for label, start, end in PANGAEA_WINDOWS_PRESENT_TO_OLDEST:
        label_slug = label.lower().replace(" ", "-")
        for parent_id, country, country_index, geometry in parent_rows:
            high_count = expected_quality[(label, country, "high")]
            low_count = expected_quality[(label, country, "low")]
            quality_class = (
                "high"
                if country_index < high_count
                else "low"
                if country_index < high_count + low_count
                else "no_pollen_data"
            )
            features.append(
                {
                    "type": "Feature",
                    "geometry": deepcopy(geometry),
                    "properties": {
                        "record_id": f"937075:{parent_id}:{label_slug}",
                        "parent_grid_record_id": parent_id,
                        "dataset_id": "937075",
                        "country": country,
                        "time_label": label,
                        "time_start_bp": start,
                        "time_end_bp": end,
                        "source_url": PANGAEA_DATASET_DOI,
                        "value_unit": "percentage_cover",
                        "quality_class": quality_class,
                        "temporal_comparability_posture": (
                            "numeric_interval_with_caveat"
                        ),
                        "bibliography_reference_keys": ["githumbi-et-al-2022"],
                        "reconstruction_values": _metric_values(),
                        "standard_errors": dict.fromkeys(PANGAEA_METRIC_KEYS, 2.25),
                    },
                }
            )
    return {
        "key": "landclim-reveals-temporal-grid",
        "geojson": {"type": "FeatureCollection", "features": features},
    }


def test_retained_cells_refuse_reassigned_geometry_and_transposed_windows() -> None:
    source = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    collection = json.loads(source.read_text(encoding="utf-8"))
    layer = {"key": "landclim-reveals-temporal-grid", "geojson": collection}
    assert build_modeled_context_manifest([layer])["feature_count"] == 1875
    parents = {
        parent: [
            row
            for row in collection["features"]
            if row["properties"].get("dataset_id") == "937075"
            and row["properties"].get("parent_grid_record_id") == parent
        ]
        for parent in ("1021", "1022")
    }
    assert all(len(rows) == 25 for rows in parents.values())
    duplicate = deepcopy(collection)
    for row in duplicate["features"]:
        if (
            row["properties"].get("dataset_id") == "937075"
            and row["properties"].get("parent_grid_record_id") == "1022"
        ):
            row["geometry"] = deepcopy(parents["1021"][0]["geometry"])
    with pytest.raises(ModeledContextContractError, match="geometry"):
        build_modeled_context_manifest([{"key": layer["key"], "geojson": duplicate}])
    swapped = deepcopy(collection)
    selected = [
        row
        for row in swapped["features"]
        if row["properties"].get("dataset_id") == "937075"
        and row["properties"].get("parent_grid_record_id") == "1021"
    ]
    selected[0]["properties"]["record_id"], selected[1]["properties"]["record_id"] = (
        selected[1]["properties"]["record_id"],
        selected[0]["properties"]["record_id"],
    )
    with pytest.raises(ModeledContextContractError, match="identity"):
        build_modeled_context_manifest([{"key": layer["key"], "geojson": swapped}])


def test_rectangle_identity_is_independent_of_ring_start_and_winding() -> None:
    ring = [[5.0, 60.0], [6.0, 60.0], [6.0, 61.0], [5.0, 61.0], [5.0, 60.0]]
    rotated = ring[2:4] + ring[:2] + [ring[2]]
    reversed_ring = list(reversed(ring))
    original = _geometry_identity(
        {"type": "Polygon", "coordinates": [ring]}, record_id="a"
    )
    assert (
        _geometry_identity({"type": "Polygon", "coordinates": [rotated]}, record_id="a")
        == original
    )
    assert (
        _geometry_identity(
            {"type": "Polygon", "coordinates": [reversed_ring]}, record_id="a"
        )
        == original
    )


def test_retained_grid_centers_bind_parent_geometry_when_authority_supplied() -> None:
    archive = REPOSITORY_ROOT / "data/landclim/raw/landclim_ii_reveals_results.zip"
    assert (
        hashlib.sha256(archive.read_bytes()).hexdigest()
        == "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86"
    )
    with ZipFile(archive) as source:
        members = sorted(
            name
            for name in source.namelist()
            if name.startswith("LANDCLIMII.RV.means.JUN2021/TW")
            and name.endswith(".RV.estimates.jun21.csv")
        )
        assert len(members) == 25
        for member in members:
            with source.open(member) as binary:
                rows = [
                    row
                    for row in csv.DictReader(
                        TextIOWrapper(binary, encoding="utf-8-sig")
                    )
                    if row["LCGRID_ID"] in PANGAEA_NORDIC_GRID_CENTERS
                ]
            centers = {
                row["LCGRID_ID"]: (float(row["lonDD"]), float(row["latDD"]))
                for row in rows
            }
            assert len(rows) == 75 and centers == PANGAEA_NORDIC_GRID_CENTERS
    path = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    collection = json.loads(path.read_text(encoding="utf-8"))
    layer = {"key": "landclim-reveals-temporal-grid", "geojson": collection}
    assert build_modeled_context_manifest([layer])["feature_count"] == 1875
    selected = {
        parent: next(
            row["geometry"]
            for row in collection["features"]
            if row["properties"].get("dataset_id") == "937075"
            and row["properties"].get("parent_grid_record_id") == parent
        )
        for parent in ("1021", "1022")
    }
    changed = deepcopy(collection)
    for row in changed["features"]:
        if row["properties"].get("dataset_id") == "937075":
            parent = row["properties"].get("parent_grid_record_id")
            if parent in selected:
                row["geometry"] = deepcopy(
                    selected["1022" if parent == "1021" else "1021"]
                )
    with pytest.raises(ModeledContextContractError, match="source center"):
        build_modeled_context_manifest([{"key": layer["key"], "geojson": changed}])


def test_complete_inventory_builds_exact_oldest_to_present_contract() -> None:
    manifest = build_modeled_context_manifest([_complete_layer()])

    assert manifest["status"] == "available"
    assert manifest["feature_count"] == 1875
    assert manifest["schema_version"] == "modeled-context-manifest.v4"
    assert manifest["quality_classes"] == ["high", "low", "no_pollen_data"]
    assert manifest["quality_class_counts"] == {
        "high": 628,
        "low": 940,
        "no_pollen_data": 307,
    }
    assert manifest["no_pollen_data_display_posture"] == "null_not_zero"
    assert manifest["download_schema_version"] == "modeled-context-visible-frame.v3"
    assert manifest["cell_count"] == 75
    assert manifest["country_cell_counts"] == {
        "Denmark": 6,
        "Finland": 19,
        "Norway": 24,
        "Sweden": 26,
    }
    assert manifest["country_quality_class_counts"] == {
        "Denmark": {"high": 50, "low": 24, "no_pollen_data": 76},
        "Finland": {"high": 84, "low": 291, "no_pollen_data": 100},
        "Norway": {"high": 226, "low": 325, "no_pollen_data": 49},
        "Sweden": {"high": 268, "low": 300, "no_pollen_data": 82},
    }
    windows = manifest["windows_oldest_to_present"]
    assert isinstance(windows, list)
    assert len(windows) == 25
    assert windows[0]["label"] == "11200-11700 BP"
    assert windows[0]["time_start_bp"] == 11200
    assert windows[0]["time_end_bp"] == 11700
    assert windows[0]["feature_count"] == 75
    assert windows[0]["no_pollen_data_count"] == 48
    assert windows[0]["quality_class_counts"] == {
        "high": 10,
        "low": 17,
        "no_pollen_data": 48,
    }
    assert windows[0]["country_counts"] == PANGAEA_COUNTRY_CELL_COUNTS
    assert windows[0]["country_quality_class_counts"] == {
        "Denmark": {"high": 0, "low": 1, "no_pollen_data": 5},
        "Finland": {"high": 1, "low": 2, "no_pollen_data": 16},
        "Norway": {"high": 5, "low": 7, "no_pollen_data": 12},
        "Sweden": {"high": 4, "low": 7, "no_pollen_data": 15},
    }
    assert sum(window["no_pollen_data_count"] for window in windows) == 307
    assert all(0 <= window["no_pollen_data_count"] <= 75 for window in windows)
    assert windows[-1]["label"] == "0-100 BP"
    assert manifest["evidence_role"] == "context_only"
    assert manifest["propagation_use_allowed"] is False
    assert manifest["interpolation_allowed"] is False
    assert manifest["dataset_doi"] == PANGAEA_DATASET_DOI
    assert manifest["method_doi"] == GITHUMBI_METHOD_DOI
    assert manifest["default_metric_family_key"] == "source_land_cover_types"
    assert manifest["metric_key"] == "OL"
    assert manifest["metric_family_count"] == 3
    assert manifest["metric_count"] == 47
    assert manifest["estimate_standard_error_pair_count"] == 88_125
    assert manifest["land_cover_pft_reconciliation_count"] == 5_625
    families = cast(list[dict[str, object]], manifest["metric_families"])
    assert [family["metric_count"] for family in families] == [31, 13, 3]
    palette = cast(list[dict[str, object]], manifest["palette"])
    assert [entry["label"] for entry in palette] == [
        "0–20%",
        ">20–40%",
        ">40–60%",
        ">60–80%",
        ">80–100%",
    ]
    assert json.dumps(manifest, sort_keys=True, separators=(",", ":")) == json.dumps(
        build_modeled_context_manifest([_complete_layer()]),
        sort_keys=True,
        separators=(",", ":"),
    )


def test_missing_dataset_is_explicitly_unavailable() -> None:
    manifest = build_modeled_context_manifest([])

    assert manifest == {
        "schema_version": "modeled-context-manifest.v4",
        "status": "unavailable",
        "reason_code": "pangaea_937075_temporal_grid_not_available",
        "evidence_role": "context_only",
        "propagation_use_allowed": False,
        "metric_families": [],
        "windows_oldest_to_present": [],
    }


def test_landclim_i_rows_are_not_mistaken_for_pangaea_937075() -> None:
    layer = _complete_layer()
    geojson = cast(dict[str, object], layer["geojson"])
    features = cast(list[dict[str, object]], geojson["features"])
    features.insert(
        0,
        {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [1, 1], [0, 1], [1, 0], [0, 0]]],
            },
            "properties": {
                "record_id": "897303:first-row",
                "dataset_id": "897303",
                "value_unit": "proportion_of_grid_cell",
                "reconstruction_values": {
                    "land_cover_types": {"Open Grass/Herb": 0.375}
                },
                "standard_errors": {"land_cover_types": {"Open Grass/Herb": 0.0225}},
            },
        },
    )

    manifest = build_modeled_context_manifest([layer])

    assert manifest["dataset_id"] == "937075"
    assert manifest["value_unit"] == "percentage_cover"
    assert manifest["metric_key"] == "OL"
    assert manifest["feature_count"] == 1875


def _first_properties(layer: dict[str, object]) -> dict[str, object]:
    geojson = cast(dict[str, object], layer["geojson"])
    features = cast(list[dict[str, object]], geojson["features"])
    return cast(dict[str, object], features[0]["properties"])


def _features(layer: dict[str, object]) -> list[dict[str, object]]:
    geojson = cast(dict[str, object], layer["geojson"])
    return cast(list[dict[str, object]], geojson["features"])


def _properties(feature: dict[str, object]) -> dict[str, object]:
    return cast(dict[str, object], feature["properties"])


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("estimate", "OL estimate must be a finite number"),
        ("comparability", "lacks modeled-time caveats"),
        ("doi", "has the wrong PANGAEA DOI"),
        ("quality", "has an unsupported or missing quality class"),
    ],
)
def test_scientifically_unsupported_rows_fail_closed(
    mutation: str, message: str
) -> None:
    layer = _complete_layer()
    row = _first_properties(layer)
    if mutation == "estimate":
        cast(dict[str, object], row["reconstruction_values"])["OL"] = None
    elif mutation == "comparability":
        row["temporal_comparability_posture"] = "comparable"
    elif mutation == "doi":
        row["source_url"] = ""
    else:
        row["quality_class"] = ""

    with pytest.raises(ModeledContextContractError, match=message):
        build_modeled_context_manifest([layer])


def test_incomplete_country_window_inventory_fails_closed() -> None:
    layer = deepcopy(_complete_layer())
    geojson = cast(dict[str, object], layer["geojson"])
    cast(list[object], geojson["features"]).pop()

    with pytest.raises(
        ModeledContextContractError,
        match="parent-grid/window topology is incomplete or duplicated",
    ):
        build_modeled_context_manifest([layer])


def test_duplicate_parent_cannot_replace_a_missing_parent_in_one_window() -> None:
    layer = _complete_layer()
    features = _features(layer)
    retained_parent = str(_properties(features[0])["parent_grid_record_id"])
    replaced = _properties(features[1])
    replaced["parent_grid_record_id"] = retained_parent
    replaced["record_id"] = f"937075:{retained_parent}:duplicate-0-100-bp"

    with pytest.raises(
        ModeledContextContractError,
        match="disagrees with its parent grid identity",
    ):
        build_modeled_context_manifest([layer])


def test_parent_geometry_must_remain_invariant_across_windows() -> None:
    layer = _complete_layer()
    features = _features(layer)
    parent_id = _properties(features[0])["parent_grid_record_id"]
    later_feature = next(
        feature
        for feature in features[1:]
        if _properties(feature)["parent_grid_record_id"] == parent_id
    )
    geometry = cast(dict[str, object], later_feature["geometry"])
    rings = cast(list[list[list[float]]], geometry["coordinates"])
    for point in rings[0]:
        point[0] += 0.01

    with pytest.raises(
        ModeledContextContractError,
        match="parent-grid geometry drifts across windows",
    ):
        build_modeled_context_manifest([layer])


def test_parent_country_drift_fails_when_country_totals_are_unchanged() -> None:
    layer = _complete_layer()
    features = _features(layer)
    denmark = next(
        feature
        for feature in features
        if _properties(feature)["time_label"] == "0-100 BP"
        and _properties(feature)["country"] == "Denmark"
    )
    finland = next(
        feature
        for feature in features
        if _properties(feature)["time_label"] == "0-100 BP"
        and _properties(feature)["country"] == "Finland"
    )
    _properties(denmark)["country"] = "Finland"
    _properties(finland)["country"] = "Denmark"

    with pytest.raises(
        ModeledContextContractError,
        match="parent-grid country assignment drifts across windows",
    ):
        build_modeled_context_manifest([layer])


def test_quality_swap_cannot_hide_behind_unchanged_global_totals() -> None:
    layer = _complete_layer()
    features = _features(layer)
    recent_high = next(
        feature
        for feature in features
        if _properties(feature)["time_label"] == "0-100 BP"
        and _properties(feature)["country"] == "Denmark"
        and _properties(feature)["quality_class"] == "high"
    )
    older_low = next(
        feature
        for feature in features
        if _properties(feature)["time_label"] == "350-700 BP"
        and _properties(feature)["country"] == "Denmark"
        and _properties(feature)["quality_class"] == "low"
    )
    _properties(recent_high)["quality_class"] = "low"
    _properties(older_low)["quality_class"] = "high"

    with pytest.raises(
        ModeledContextContractError,
        match="country/window quality inventory differs from the source workbook",
    ):
        build_modeled_context_manifest([layer])


def test_quality_class_distribution_drift_fails_closed() -> None:
    layer = _complete_layer()
    geojson = cast(dict[str, object], layer["geojson"])
    features = cast(list[dict[str, object]], geojson["features"])
    row = cast(dict[str, object], features[-1]["properties"])
    assert row["quality_class"] == "no_pollen_data"
    row["quality_class"] = "high"

    with pytest.raises(
        ModeledContextContractError,
        match="quality-class inventory differs from the source workbook",
    ):
        build_modeled_context_manifest([layer])


@pytest.mark.parametrize("value_group", ["reconstruction_values", "standard_errors"])
def test_every_metric_requires_a_matching_estimate_and_error_key(
    value_group: str,
) -> None:
    layer = _complete_layer()
    row = _first_properties(layer)
    cast(dict[str, object], row[value_group]).pop("Picea")

    with pytest.raises(
        ModeledContextContractError,
        match="metric keys differ from the source header",
    ):
        build_modeled_context_manifest([layer])


def test_land_cover_totals_must_reconcile_to_source_pft_codes() -> None:
    layer = _complete_layer()
    row = _first_properties(layer)
    cast(dict[str, object], row["reconstruction_values"])["ISTS"] = 2.0

    with pytest.raises(
        ModeledContextContractError,
        match="ST does not reconcile to source PFT codes",
    ):
        build_modeled_context_manifest([layer])


@pytest.mark.parametrize(
    ("metric", "family"), [("Pinus", "taxa"), ("TBE1", "PFT"), ("ET", "land cover")]
)
def test_each_exhaustive_family_requires_its_percentage_denominator(
    metric: str, family: str
) -> None:
    values = _metric_values()
    _validate_family_closure(values, record_id="test")
    values[metric] -= 1.0
    with pytest.raises(
        ModeledContextContractError, match=rf"{family} percentage cover"
    ):
        _validate_family_closure(values, record_id="test")


@pytest.mark.parametrize(
    "offset,accepted",
    [(0.9e-9, True), (-0.9e-9, True), (1.1e-9, False), (-1.1e-9, False)],
)
@pytest.mark.parametrize(
    ("metric", "family"), [("Pinus", "taxa"), ("TBE1", "PFT"), ("ET", "land cover")]
)
def test_percentage_closure_uses_an_absolute_rounding_budget(
    offset: float, accepted: bool, metric: str, family: str
) -> None:
    values = _metric_values()
    values.update({"TBE1": 49.0, "ET": 99.0, "IBS": 1.0, "ST": 1.0})
    values[metric] += offset
    if accepted:
        _validate_family_closure(values, record_id="test")
    else:
        with pytest.raises(
            ModeledContextContractError, match=rf"{family} percentage cover"
        ):
            _validate_family_closure(values, record_id="test")


def test_coordinated_pft_and_land_cover_increase_cannot_hide_extra_mass() -> None:
    layer = _complete_layer()
    row = _first_properties(layer)
    values = cast(dict[str, float], row["reconstruction_values"])
    values["TBE1"] -= 20.0
    values["ET"] -= 20.0
    values["GL"] = 20.0
    values["OL"] = 20.0
    # TSE and ET both grow by 10; each local source component still reconciles.
    values["TSE"] += 10.0
    values["ET"] += 10.0
    with pytest.raises(ModeledContextContractError, match="PFT percentage cover"):
        build_modeled_context_manifest([layer])


def test_zero_mass_and_tiny_nonzero_mass_are_distinct() -> None:
    zero = dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0)
    row: dict[str, object] = {
        "quality_class": "low",
        "reconstruction_values": zero,
        "standard_errors": dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0),
    }
    _validate_metric_pairs(row, record_id="zero-mass")
    tiny = dict(zero)
    tiny["Pinus"] = 5e-324
    row["reconstruction_values"] = tiny
    with pytest.raises(ModeledContextContractError, match="taxa percentage cover"):
        _validate_metric_pairs(row, record_id="tiny-mass")
    inconsistent = dict(zero)
    inconsistent["TBE1"] = 1.0
    inconsistent["ET"] = 1.0
    row["reconstruction_values"] = inconsistent
    with pytest.raises(ModeledContextContractError, match="zero-mass taxa"):
        _validate_metric_pairs(row, record_id="inconsistent-zero")


def test_repository_pangaea_surface_matches_presentation_contract() -> None:
    source_path = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    source_bytes = source_path.read_bytes()
    assert (
        hashlib.sha256(source_bytes).hexdigest()
        == "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e"
    )
    geojson = json.loads(source_bytes)
    layer = build_external_polygon_layer(geojson, source_path=source_path)

    manifest = build_modeled_context_manifest([layer])

    assert manifest["status"] == "available"
    assert manifest["feature_count"] == 1875
    assert manifest["metric_count"] == 47
    assert manifest["estimate_standard_error_pair_count"] == 88_125
    assert manifest["land_cover_pft_reconciliation_count"] == 5_625
    assert manifest["quality_class_counts"] == {
        "high": 628,
        "low": 940,
        "no_pollen_data": 307,
    }
    assert len(cast(list[object], manifest["windows_oldest_to_present"])) == 25


@pytest.mark.parametrize(
    "rings",
    [
        [[[0, 0], [1, 1], [0, 1], [1, 0], [0, 0]]],
        [[[0, 0], [1, 0], [2, 0], [0, 0]]],
        [[[0, 0], [1, 0], [1, 0], [0, 1], [0, 0]]],
        [
            [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]],
            [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8], [0.2, 0.2]],
        ],
        [[[-179, 1], [179, 1], [179, 2], [-179, 2], [-179, 1]]],
        [[[0, 89], [1, 89], [1, 90], [0, 90], [0, 89]]],
        [[[0, -90], [1, -90], [1, -89], [0, -89], [0, -90]]],
        [[[0, 1], [180, 1], [180, 2], [0, 2], [0, 1]]],
        [[[180, 1], [181, 1], [181, 2], [180, 2], [180, 1]]],
    ],
)
def test_parent_geometry_rejects_consistently_invalid_cell_in_every_window(
    rings: list[object],
) -> None:
    layer = _complete_layer()
    features = _features(layer)
    parent = _properties(features[0])["parent_grid_record_id"]
    affected = [
        f for f in features if _properties(f)["parent_grid_record_id"] == parent
    ]
    assert len(affected) == 25
    for feature in affected:
        feature["geometry"] = {"type": "Polygon", "coordinates": deepcopy(rings)}
    with pytest.raises(ModeledContextContractError, match="geometry"):
        build_modeled_context_manifest([layer])


@pytest.mark.parametrize(
    "ring",
    [
        [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]],
        [[1, 1], [1, 0], [0, 0], [0, 1], [1, 1]],
        [[-180, -89], [-179, -89], [-179, -88], [-180, -88], [-180, -89]],
        [[179, 88], [180, 88], [180, 89], [179, 89], [179, 88]],
        [[-180, 1], [-(2**-48), 1], [-(2**-48), 2], [-180, 2], [-180, 1]],
    ],
)
def test_cell_rectangle_allows_both_windings_and_declared_boundaries(
    ring: list[list[float]],
) -> None:
    assert _geometry_identity(
        {"type": "Polygon", "coordinates": [ring]}, record_id="test"
    )


def test_coordinate_integer_overflow_is_a_contract_error() -> None:
    ring = [[0, 0], [10**1000, 0], [10**1000, 1], [0, 1], [0, 0]]
    with pytest.raises(ModeledContextContractError, match="finite number"):
        _geometry_identity({"type": "Polygon", "coordinates": [ring]}, record_id="test")


def test_window_zero_mass_inventory_excludes_no_pollen_quality_rows() -> None:
    layer = _complete_layer()
    rows = [cast(dict[str, Any], feature["properties"]) for feature in _features(layer)]
    observed = next(
        row
        for row in rows
        if row["country"] == "Sweden"
        and row["time_label"] == "350-700 BP"
        and row["quality_class"] != "no_pollen_data"
    )
    absent = next(
        row
        for row in rows
        if row["time_label"] == "350-700 BP"
        and row["quality_class"] == "no_pollen_data"
    )
    for row in (observed, absent):
        row["reconstruction_values"] = dict.fromkeys(PANGAEA_METRIC_KEYS, 0.0)
    manifest = build_modeled_context_manifest([layer])
    windows = cast(list[dict[str, Any]], manifest["windows_oldest_to_present"])
    window = next(row for row in windows if row["label"] == "350-700 BP")
    assert window["invalid_zero_mass_count"] == 1
    assert window["country_invalid_zero_mass_counts"]["Sweden"] == 1
    assert window["country_invalid_zero_mass_counts"].get(absent["country"], 0) == 0
