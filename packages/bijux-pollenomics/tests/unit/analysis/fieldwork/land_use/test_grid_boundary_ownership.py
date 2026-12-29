"""Preserve source-grid ownership at shared edges and through publication."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork import land_use
from bijux_pollenomics.analysis.fieldwork.land_use import spatial
from bijux_pollenomics.analysis.fieldwork.land_use.models import _Target
from bijux_pollenomics.analysis.fieldwork.land_use.synthesis import build_synthesis
from tests.support.repository import REPOSITORY_ROOT


def _target(longitude: float, latitude: float) -> _Target:
    return _Target(
        "Boundary",
        "Boundary",
        latitude,
        longitude,
        "archaeological_wetland_context",
        "included",
        "Synthetic boundary control.",
        "Synthetic point.",
    )


def _rect(west: float, south: float) -> dict[str, object]:
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [west, south],
                [west + 1, south],
                [west + 1, south + 1],
                [west, south + 1],
                [west, south],
            ]
        ],
    }


def test_half_open_edge_corner_and_exterior_maximum() -> None:
    cells = [_rect(13, 56), _rect(14, 56), _rect(13, 57), _rect(14, 57)]
    for longitude, latitude, expected in [
        (13.5, 56.5, 0),
        (14, 56.5, 1),
        (14, 57, 3),
        (15, 57, None),
        (14.000001, 56.5, 1),
        (13.999999, 56.5, 0),
    ]:
        selected = [
            i
            for i, geometry in enumerate(cells)
            if land_use._polygon_contains(
                geometry, longitude=longitude, latitude=latitude
            )
        ]
        assert selected == ([] if expected is None else [expected])


def test_overlapping_same_window_is_explicitly_refused_in_either_order() -> None:
    features = [
        {
            "geometry": _rect(13, 56),
            "properties": {
                "dataset_id": "937075",
                "parent_grid_record_id": parent,
                "time_start_bp": 0,
                "time_end_bp": 100,
            },
        }
        for parent in ("a", "b")
    ]
    for rows in (features, list(reversed(features))):
        with pytest.raises(ValueError, match="ambiguous grid ownership"):
            spatial.require_unique_grid_windows(_target(13.5, 56.5), rows)


def test_overlapping_distinct_parents_cannot_alternate_across_windows() -> None:
    features = [
        {
            "geometry": _rect(13, 56),
            "properties": {
                "dataset_id": "937075",
                "parent_grid_record_id": parent,
                "time_start_bp": start,
                "time_end_bp": start + 100,
            },
        }
        for parent, start in (("a", 0), ("b", 100))
    ]
    for rows in (features, list(reversed(features))):
        with pytest.raises(ValueError, match="ambiguous grid ownership across windows"):
            spatial.require_unique_grid_windows(_target(13.5, 56.5), rows)


@pytest.mark.parametrize("different_windows", [False, True])
def test_synthesis_refuses_ambiguous_selected_rows_after_source_admission(
    monkeypatch: pytest.MonkeyPatch, different_windows: bool
) -> None:
    source = [
        row
        for row in _retained()
        if row["properties"].get("record_id") == "937075:830:0-100-bp"
    ]
    assert len(source) == 1
    selected = [
        {
            "properties": {
                "parent_grid_record_id": parent,
                "time_start_bp": start,
                "time_end_bp": end,
            }
        }
        for parent, start, end in (
            ("a", 0, 100),
            ("b", 100, 350) if different_windows else ("b", 0, 100),
        )
    ]
    for rows in (selected, list(reversed(selected))):
        monkeypatch.setattr(
            land_use, "_target_landclim_features", lambda *_, rows=rows: rows
        )
        with pytest.raises(ValueError, match="ambiguous grid ownership"):
            _synthesis(source, _target(14.5, 56.5))


@pytest.mark.parametrize(
    "longitude,latitude",
    [(float("nan"), 56.0), (181.0, 56.0), (14.0, 91.0), (True, 56.0)],
)
def test_invalid_target_is_refused_even_when_no_grid_matches(
    longitude: float, latitude: float
) -> None:
    target = _target(longitude, latitude)
    with pytest.raises(ValueError, match="invalid coordinates"):
        _synthesis([], target)
    with pytest.raises(ValueError, match="invalid coordinates"):
        land_use._polygon_contains(
            _rect(13, 56), longitude=longitude, latitude=latitude
        )


@pytest.mark.parametrize(
    "geometry",
    [
        {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [0, 2], [0, 0]]]},
        {"type": "Polygon", "coordinates": []},
        {
            "type": "Polygon",
            "coordinates": [
                [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]],
                [[0.2, 0.2], [0.4, 0.2], [0.4, 0.4], [0.2, 0.4], [0.2, 0.2]],
            ],
        },
    ],
)
def test_unsupported_polygon_cannot_be_treated_as_a_rectangle(
    geometry: dict[str, object],
) -> None:
    with pytest.raises(ValueError, match="rectangle"):
        land_use._polygon_contains(geometry, longitude=0.3, latitude=0.3)


def _retained() -> list[dict[str, object]]:
    path = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def test_retained_937075_edge_is_invariant_under_source_order() -> None:
    features = _retained()
    for longitude, latitude, expected in [
        (14.5, 56.5, {"830"}),
        (14, 56.5, {"830"}),
        (14, 57, {"880"}),
    ]:
        forward = land_use._target_landclim_features(
            _target(longitude, latitude), features
        )
        reverse = land_use._target_landclim_features(
            _target(longitude, latitude), list(reversed(features))
        )
        assert {
            row["properties"]["parent_grid_record_id"] for row in forward
        } == expected
        assert [row["properties"]["record_id"] for row in forward] == [
            row["properties"]["record_id"] for row in reverse
        ]
        assert len(forward) == 25 * len(expected)


def _synthesis(
    features: list[dict[str, object]], target: _Target, *, sead_features=()
) -> tuple[dict[str, object], str]:
    payload = build_synthesis(
        context_root=Path("/unused"),
        lake_report=SimpleNamespace(assessments=()),
        human_localities=(),
        animal_localities=(),
        load_features=lambda path: (
            features if "landclim" in str(path) else sead_features
        ),
        synthesis_targets=lambda report: (target,),
        target_landclim_features=land_use._target_landclim_features,
        target_row=land_use._target_row,
        overlapping_geojson_context=land_use._overlapping_geojson_context,
        overlapping_human_context=lambda **kwargs: {
            "sample_count": 0,
            "locality_count": 0,
        },
        overlapping_animal_context=lambda **kwargs: {
            "sample_count": 0,
            "locality_count": 0,
        },
        number=land_use._number,
        cross_proxy_posture=land_use._cross_proxy_posture,
        dataset_id="937075",
        context_radius_km=20,
    )
    return payload, land_use.render_sweden_land_use_synthesis_markdown(payload)


def test_selected_edge_cell_reaches_synthesis_and_markdown() -> None:
    source = _retained()
    recent = [
        row
        for row in source
        if row["properties"].get("dataset_id") == "937075"
        and row["properties"].get("parent_grid_record_id") in {"829", "830"}
        and row["properties"].get("time_start_bp") == 0
    ]
    assert len(recent) == 2
    target = _target(14, 56.5)

    forward, rendered = _synthesis(recent, target)
    reverse, rendered_reverse = _synthesis(list(reversed(recent)), target)
    assert forward == reverse and rendered == rendered_reverse
    rows = forward["rows"]
    assert len(rows) == 1
    assert rows[0]["landclim_record_id"] == "937075:830:0-100-bp"
    assert rows[0]["open_land_cover"] == pytest.approx(26.1875918656277)
    assert "26.188" in rendered

    exterior, outside_rendered = _synthesis(recent, _target(15, 57))
    assert exterior["rows"] == []
    assert (
        exterior["target_decisions"][0]["landclim_coverage_posture"]
        == "outside_governed_grid"
    )
    assert "outside_governed_grid" in outside_rendered
    assert "west and south edges" in outside_rendered
    assert "exterior maximum" in outside_rendered
