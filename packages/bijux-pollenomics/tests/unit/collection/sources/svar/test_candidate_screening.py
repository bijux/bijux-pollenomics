"""Replay native projected geometry before testing its screening decisions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from pyproj import Transformer
import pytest

from bijux_pollenomics.analysis import (
    build_sweden_lake_candidate_registry,
    write_sweden_lake_candidate_registry,
)
from bijux_pollenomics.collection.sources.svar.capture import capture_svar_wfs
from bijux_pollenomics.collection.sources.svar.collection import replay_svar_data

from .test_capture import hits, page

_EAST = 580_000
_NORTH = 7_360_000
_CONCAVE = (
    (0, 0),
    (10_000, 0),
    (10_000, 10_000),
    (9_000, 10_000),
    (9_000, 1_000),
    (1_000, 1_000),
    (1_000, 10_000),
    (0, 10_000),
)
_CONVEX = ((0, 0), (10_000, 0), (10_000, 10_000), (0, 10_000))
_BOWTIE = ((0, 0), (10_000, 10_000), (0, 10_000), (10_000, 0))


def _screen(
    root: Path,
    polygon: tuple[tuple[int, int], ...],
    points: dict[str, tuple[float, float]],
    *,
    hole: tuple[tuple[int, int], ...] | None = None,
) -> tuple[dict[str, object], dict[str, object]]:
    def ring_text(vertices: tuple[tuple[int, int], ...]) -> bytes:
        return " ".join(
            f"{_NORTH + y} {_EAST + x}" for x, y in (*vertices, vertices[0])
        ).encode()

    encoded = (
        page(("test-lake",))
        .replace(
            b"7364709 579976 7364730 579953 7364740 579980 7364709 579976",
            ring_text(polygon),
        )
        .replace(b"<ms:AREA>", b"<ms:VYNAMN>Test Lake</ms:VYNAMN><ms:AREA>")
    )
    if hole is not None:
        interior = (
            b'<gml:interior><gml:LinearRing><gml:posList srsDimension="2">'
            + ring_text(hole)
            + b"</gml:posList></gml:LinearRing></gml:interior>"
        )
        encoded = encoded.replace(b"</gml:Polygon>", interior + b"</gml:Polygon>")

    def fetch(params: dict[str, str]) -> bytes:
        return hits(1) if params.get("RESULTTYPE") == "hits" else encoded

    capture = root / "capture"
    captured_sha = capture_svar_wfs(capture, fetch=fetch)
    replay = replay_svar_data(capture, root / "replayed", expected_sha256=captured_sha)
    wgs84 = Transformer.from_crs("EPSG:3006", "OGC:CRS84", always_xy=True)
    pollen = root / "pollen.json"
    pollen.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "Point",
                            "coordinates": wgs84.transform(_EAST + x, _NORTH + y),
                        },
                        "properties": {
                            "country": "Sweden",
                            "layer_key": "control",
                            "record_id": identity,
                        },
                    }
                    for identity, (x, y) in points.items()
                ],
            }
        )
    )
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=replay.normalized_lake_geojson_path,
        pollen_geojson_paths=[pollen],
        generated_on="2026-12-28",
        named_targets=[],
    )
    write_sweden_lake_candidate_registry(
        registry_path=root / "candidates.geojson",
        review_path=root / "review.json",
        registry=registry,
        review=review,
    )
    return registry, review


def _matches(registry: dict[str, object]) -> list[tuple[object, object]]:
    features = cast(list[dict[str, object]], registry["features"])
    properties = [
        cast(dict[str, object], feature["properties"]) for feature in features
    ]
    return [(row["sjoid"], row["matched_pollen_records"]) for row in properties]


@pytest.mark.parametrize("reverse", [False, True])
def test_concave_capture_selection_survives_every_ring_start(
    tmp_path: Path, reverse: bool
) -> None:
    ring = _CONCAVE[::-1] if reverse else _CONCAVE
    observed = []
    candidate_bytes = set()
    for offset in range(len(ring)):
        registry, _ = _screen(
            tmp_path / str(offset),
            ring[offset:] + ring[:offset],
            {"interior": (500, 8500), "outside_in_concavity": (5000, 8500)},
        )
        observed.append(_matches(registry))
        candidate_bytes.add(
            (tmp_path / str(offset) / "candidates.geojson").read_bytes()
        )
    assert observed == [[("test-lake", ["control:interior"])]] * len(ring)
    assert len(candidate_bytes) == 1
    source = json.loads(candidate_bytes.pop())
    [candidate] = source["features"]
    longitude, latitude = candidate["geometry"]["coordinates"]
    grid = Transformer.from_crs("OGC:CRS84", "EPSG:3006", always_xy=True)
    x, y = grid.transform(longitude, latitude)
    assert 0 < x - _EAST < 10_000 and 0 < y - _NORTH < 10_000
    assert x - _EAST < 1000 or x - _EAST > 9000 or y - _NORTH < 1000


def test_source_polygon_boundary_controls_the_screening_threshold(
    tmp_path: Path,
) -> None:
    registry, review = _screen(
        tmp_path,
        _CONVEX,
        {
            "interior": (5_000, 5_000),
            "inside_threshold": (12_499, 5_000),
            "threshold": (12_500, 5_000),
            "outside_threshold": (12_501, 5_000),
        },
    )
    assert _matches(registry) == [
        ("test-lake", ["control:interior", "control:inside_threshold"])
    ]
    assert cast(dict[str, object], review["owner_reconciliation"])[
        "pollen_geometry_refusal_counts"
    ] == {"distance_threshold_unresolved": 1}


def test_structurally_replayable_invalid_ring_withholds_a_candidate(
    tmp_path: Path,
) -> None:
    registry, review = _screen(tmp_path, _BOWTIE, {"near": (5_000, 5_000)})
    assert registry["features"] == []
    owner_review = cast(dict[str, object], review["owner_reconciliation"])
    assert owner_review["source_geometry_refusal_counts"] == {
        "invalid_polygon_topology": 1
    }
    assert owner_review["pollen_geometry_refusal_counts"] == {
        "unresolved_lake_geometry": 1
    }


def test_lake_hole_remains_outside_the_water_surface(tmp_path: Path) -> None:
    registry, _ = _screen(
        tmp_path,
        _CONVEX,
        {"in_hole": (5_000, 5_000), "in_water": (500, 500)},
        hole=((1_000, 1_000), (9_000, 1_000), (9_000, 9_000), (1_000, 9_000)),
    )
    assert _matches(registry) == [("test-lake", ["control:in_water"])]


def _make_feature(identity: str, geometry: dict[str, object]) -> dict[str, object]:
    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {
            "country": "Sweden",
            "sjoid": identity,
            "name": identity,
            "record_id": identity,
            "layer_key": "control",
            "area_km2": 1,
            "area_unit": "km2",
        },
    }


def _offset_ring(
    ring: tuple[tuple[int, int], ...], *, shift: int = 0
) -> list[tuple[float, float]]:
    geographic = Transformer.from_crs("EPSG:3006", "OGC:CRS84", always_xy=True)
    return [
        geographic.transform(_EAST + x + shift, _NORTH + y) for x, y in (*ring, ring[0])
    ]


def _prepared_screen(
    root: Path, lakes: list[dict[str, object]], points: list[dict[str, object]]
) -> tuple[dict[str, object], dict[str, object]]:
    root.mkdir()
    source, pollen = root / "svar.geojson", root / "pollen.geojson"
    for path, features in ((source, lakes), (pollen, points)):
        path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    return build_sweden_lake_candidate_registry(
        svar_geojson_path=source,
        pollen_geojson_paths=[pollen],
        generated_on="2026-12-28",
        named_targets=[],
    )


def _point(identity: str, east: float, north: float) -> dict[str, object]:
    geographic = Transformer.from_crs("EPSG:3006", "OGC:CRS84", always_xy=True)
    return _make_feature(
        identity,
        {
            "type": "Point",
            "coordinates": geographic.transform(_EAST + east, _NORTH + north),
        },
    )


def test_disjoint_parts_share_a_stable_owner_and_anchor(tmp_path: Path) -> None:
    parts = [[_offset_ring(_CONVEX)], [_offset_ring(_CONVEX, shift=20_000)]]
    points = [_point("inside_second", 29_000, 9_000), _point("between", 15_000, 5_000)]
    candidates = []
    for name, components in (("native", parts), ("permuted", parts[::-1])):
        registry, review = _prepared_screen(
            tmp_path / name,
            [
                _make_feature(
                    "multipolygon", {"type": "MultiPolygon", "coordinates": components}
                )
            ],
            points,
        )
        assert review["pollen_linked_lake_count"] == 1
        assert _matches(registry) == [("multipolygon", ["control:inside_second"])]
        candidates.append(registry)
    assert candidates[0] == candidates[1]


@pytest.mark.parametrize("shift", [0, 50_000])
def test_invalid_competing_surface_only_blocks_within_its_envelope(
    tmp_path: Path, shift: int
) -> None:
    lake = _make_feature(
        "valid", {"type": "Polygon", "coordinates": [_offset_ring(_CONVEX)]}
    )
    invalid = _make_feature(
        "invalid",
        {"type": "Polygon", "coordinates": [_offset_ring(_BOWTIE, shift=shift)]},
    )
    registry, review = _prepared_screen(
        tmp_path / "screen", [lake, invalid], [_point("native", 100, 100)]
    )
    assert _matches(registry) == ([("valid", ["control:native"])] if shift else [])
    owners = cast(dict[str, object], review["owner_reconciliation"])
    assert owners["source_geometry_refusal_counts"] == {"invalid_polygon_topology": 1}
    assert owners["pollen_geometry_refusal_counts"] == (
        {} if shift else {"unresolved_lake_geometry": 1}
    )


def test_out_of_domain_pollen_point_is_unresolved_in_surface_screen(
    tmp_path: Path,
) -> None:
    lake = _make_feature(
        "valid", {"type": "Polygon", "coordinates": [_offset_ring(_CONVEX)]}
    )
    outside = _make_feature("outside", {"type": "Point", "coordinates": [0, 0]})
    registry, review = _prepared_screen(tmp_path / "screen", [lake], [outside])
    assert _matches(registry) == []
    owners = cast(dict[str, object], review["owner_reconciliation"])
    assert owners["pollen_geometry_refusal_counts"] == {
        "point_outside_svar_distance_domain": 1
    }


def test_remote_polygon_preserves_the_point_threshold_decision(tmp_path: Path) -> None:
    source_point = _make_feature(
        "point_lake", {"type": "Point", "coordinates": [15, 60.02247]}
    )
    remote_surface = _make_feature(
        "remote",
        {"type": "Polygon", "coordinates": [_offset_ring(_CONVEX, shift=50_000)]},
    )
    pollen = [_make_feature("near", {"type": "Point", "coordinates": [15, 60]})]
    point_only, _ = _prepared_screen(tmp_path / "points", [source_point], pollen)
    mixed, _ = _prepared_screen(
        tmp_path / "mixed", [source_point, remote_surface], pollen
    )
    assert _matches(point_only) == _matches(mixed) == [("point_lake", ["control:near"])]
    assert (
        cast(dict[str, object], point_only["selection"])["pollen_match_distance_method"]
        == "source_point_haversine"
    )
    assert (
        cast(dict[str, object], mixed["selection"])["pollen_match_distance_method"]
        == "separate_surface_grid_and_point_haversine"
    )
    [legacy] = cast(list[dict[str, object]], point_only["features"])
    [retained] = cast(list[dict[str, object]], mixed["features"])
    assert retained == legacy
    assert (
        cast(dict[str, object], legacy["properties"])["nearest_pollen_distance_km"]
        == 2.4986
    )


def test_competing_point_and_surface_remain_unresolved_at_mixed_scale(
    tmp_path: Path,
) -> None:
    point = _point("point_lake", 300, 300)
    surface = _make_feature(
        "surface", {"type": "Polygon", "coordinates": [_offset_ring(_CONVEX)]}
    )
    pollen = [_point("inside", 100, 100)]
    registry, review = _prepared_screen(tmp_path / "mixed", [point, surface], pollen)
    assert _matches(registry) == []
    owners = cast(dict[str, object], review["owner_reconciliation"])
    assert owners["pollen_geometry_refusal_counts"] == {
        "incomparable_point_and_surface_candidates": 1
    }
