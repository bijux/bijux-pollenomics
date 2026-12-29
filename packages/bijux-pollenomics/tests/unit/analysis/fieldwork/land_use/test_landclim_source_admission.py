"""Source-bound controls for modeled fieldwork admission."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.fieldwork.land_use import quality
from tests.unit.analysis.fieldwork.land_use.test_grid_boundary_ownership import (
    _synthesis,
    _target,
)


def _root() -> Path:
    for path in Path(__file__).resolve().parents:
        if (path / "packages/bijux-pollenomics/pyproject.toml").is_file():
            return path
    raise RuntimeError("Repository root not found")


@pytest.fixture(scope="module")
def retained() -> list[dict[str, Any]]:
    path = (
        _root() / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e"
    )
    return json.loads(raw)["features"]


def test_actual_retained_nordic_rows_pass_pangaea_source_admission(retained) -> None:
    quality.validate_landclim_source_rows(retained)


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate",
        "equal_duplicate",
        "fraction",
        "over_100",
        "reversed",
        "wrong_dataset",
        "wrong_dataset_and_doi",
        "wrong_dataset_and_doi_spaced_key",
        "bool_bound",
    ],
)
def test_unselected_source_defects_refuse_before_target_selection(
    retained, mutation
) -> None:
    row = deepcopy(
        next(
            x
            for x in retained
            if x["properties"].get("dataset_id") == "937075"
            and x["properties"]["quality_class"] != "no_pollen_data"
        )
    )
    values = row["properties"]
    if mutation in {"duplicate", "equal_duplicate"}:
        rows = [row, deepcopy(row)]
        if mutation == "duplicate":
            other = next(
                x["properties"]
                for x in retained
                if x["properties"].get("dataset_id") == "937075"
                and x["properties"]["quality_class"] == values["quality_class"]
                and x["properties"]["reconstruction_values"]
                != values["reconstruction_values"]
            )
            for key in ("reconstruction_values", "standard_errors"):
                rows[1]["properties"][key] = deepcopy(other[key])
            quality.validate_landclim_source_rows([rows[1]])
    else:
        rows = [row]
        if mutation == "fraction":
            values["value_unit"] = "fraction"
        elif mutation == "over_100":
            values["reconstruction_values"]["OL"] = 125
        elif mutation == "wrong_dataset":
            values["dataset_id"] = "other"
        elif mutation in {"wrong_dataset_and_doi", "wrong_dataset_and_doi_spaced_key"}:
            values["dataset_id"] = "897303"
            values["source_url"] = "https://doi.org/10.1594/PANGAEA.897303"
            if mutation == "wrong_dataset_and_doi_spaced_key":
                values["record_id"] = " " + values["record_id"]
        elif mutation == "bool_bound":
            values["time_start_bp"] = False
        else:
            values["time_start_bp"], values["time_end_bp"] = (
                values["time_end_bp"],
                values["time_start_bp"],
            )
    match = (
        "contradictory duplicate"
        if mutation == "duplicate"
        else "identical duplicate"
        if mutation == "equal_duplicate"
        else None
    )
    with pytest.raises(ValueError, match=match):
        quality.validate_landclim_source_rows(rows)
    with pytest.raises(ValueError, match=match):
        quality.validate_landclim_source_rows(list(reversed(rows)))


def test_no_pollen_source_still_requires_valid_unit(retained) -> None:
    row = deepcopy(
        next(
            x
            for x in retained
            if x["properties"].get("dataset_id") == "937075"
            and x["properties"]["quality_class"] == "no_pollen_data"
        )
    )
    quality.validate_landclim_source_rows([row])
    row["properties"]["value_unit"] = "fraction"
    with pytest.raises(ValueError):
        quality.validate_landclim_source_rows([row])


def test_source_geometry_cannot_be_swapped_between_parents(retained) -> None:
    rows = [
        deepcopy(x)
        for x in retained
        if x["properties"].get("dataset_id") == "937075"
        and x["properties"].get("time_start_bp") == 0
    ][:2]
    assert len(rows) == 2
    quality.validate_landclim_source_rows(rows)
    rows[0]["geometry"], rows[1]["geometry"] = rows[1]["geometry"], rows[0]["geometry"]
    with pytest.raises(ValueError, match="geometry differs from its center"):
        quality.validate_landclim_source_rows(rows)


def test_genuine_small_percentage_is_not_rescaled(retained) -> None:
    row = next(
        x
        for x in retained
        if x["properties"].get("record_id") == "937075:1021:0-100-bp"
    )
    values = row["properties"]["reconstruction_values"]
    assert values["Cerealia.t"] == pytest.approx(0.534437646804121)
    quality.validate_landclim_source_rows([row])
    admitted, posture = quality.modeled_values(
        row["properties"],
        quality_class=row["properties"]["quality_class"],
        number=float,
    )
    assert posture == "available"
    assert admitted["Cerealia.t"] == pytest.approx(0.534437646804121)


def test_public_synthesis_refuses_corrupt_unselected_source_row(retained) -> None:
    rows = [
        deepcopy(x)
        for x in retained
        if x["properties"].get("record_id")
        in {"937075:830:0-100-bp", "937075:1021:0-100-bp"}
    ]
    assert len(rows) == 2
    result, _ = _synthesis(rows, _target(14.5, 56.5))
    assert len(result["rows"]) == 1
    with pytest.raises(ValueError, match="identical duplicate"):
        _synthesis([*rows, deepcopy(rows[1])], _target(14.5, 56.5))
    swapped = deepcopy(rows)
    swapped[0]["geometry"], swapped[1]["geometry"] = (
        swapped[1]["geometry"],
        swapped[0]["geometry"],
    )
    with pytest.raises(ValueError, match="geometry differs from its center"):
        _synthesis(swapped, _target(14.5, 56.5))
    other = next(x for x in rows if x["properties"]["parent_grid_record_id"] == "1021")
    other["properties"]["value_unit"] = "fraction"
    with pytest.raises(ValueError, match="unit"):
        _synthesis(rows, _target(14.5, 56.5))


def test_real_synthesis_refuses_conflicting_retained_cell_vectors_in_both_orders(
    retained,
) -> None:
    by_id = {
        row["properties"].get("record_id"): row
        for row in retained
        if row["properties"].get("dataset_id") == "937075"
    }
    recent = deepcopy(by_id["937075:829:0-100-bp"])
    earlier = by_id["937075:829:100-350-bp"]
    competing = deepcopy(recent)
    for field in ("reconstruction_values", "standard_errors"):
        competing["properties"][field] = deepcopy(earlier["properties"][field])
    target = _target(13.5, 56.5)
    first, _ = _synthesis([recent], target)
    second, _ = _synthesis([competing], target)
    assert first["rows"][0]["open_land_cover"] == pytest.approx(55.7001065323569)
    assert second["rows"][0]["open_land_cover"] == pytest.approx(70.7760234613997)
    for rows in ([recent, competing], [competing, recent]):
        with pytest.raises(ValueError, match="contradictory duplicate"):
            _synthesis(rows, target)
