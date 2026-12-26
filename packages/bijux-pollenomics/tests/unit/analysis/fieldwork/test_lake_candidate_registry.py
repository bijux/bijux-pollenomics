from __future__ import annotations

import json
from pathlib import Path
import tempfile
from typing import cast

from bijux_pollenomics.analysis import (
    build_sweden_lake_candidate_registry,
    write_sweden_lake_candidate_registry,
)


def _lake_feature(
    *, lake_id: str, name: str, longitude: float, latitude: float, area_km2: float
) -> dict[str, object]:
    offset = 0.01
    return {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [longitude - offset, latitude - offset],
                    [longitude + offset, latitude - offset],
                    [longitude + offset, latitude + offset],
                    [longitude - offset, latitude + offset],
                    [longitude - offset, latitude - offset],
                ]
            ],
        },
        "properties": {
            "source": "SMHI SVAR",
            "country": "SE",
            "record_id": lake_id,
            "sjoid": lake_id,
            "name": name,
            "area_km2": area_km2,
            "area_unit": "km2",
            "source_url": f"https://example.test/svar/{lake_id}",
        },
    }


def test_candidate_registry_resolves_pollen_lakes_and_named_targets() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        svar_path = root / "sweden_lake_registry.geojson"
        pollen_path = root / "pollen.geojson"
        svar_path.write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        _lake_feature(
                            lake_id="alpha",
                            name="Lake Alpha",
                            longitude=14.0,
                            latitude=57.0,
                            area_km2=0.12,
                        ),
                        _lake_feature(
                            lake_id="beta",
                            name="Lake Beta",
                            longitude=15.0,
                            latitude=58.0,
                            area_km2=2.4,
                        ),
                    ],
                }
            ),
            encoding="utf-8",
        )
        pollen_path.write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {
                                "type": "Point",
                                "coordinates": [14.001, 57.001],
                            },
                            "properties": {
                                "country": "Sweden",
                                "layer_key": "neotoma-pollen",
                                "record_id": "pollen-alpha",
                            },
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        registry, review = build_sweden_lake_candidate_registry(
            svar_geojson_path=svar_path,
            pollen_geojson_paths=(pollen_path,),
            generated_on="2026-08-01",
            named_targets=("Lake Beta", "Missing marsh"),
        )

        selection = cast(dict[str, object], registry["selection"])
        alpha, beta = cast(list[dict[str, object]], registry["features"])
        alpha_properties = cast(dict[str, object], alpha["properties"])
        beta_properties = cast(dict[str, object], beta["properties"])
        named_targets = cast(list[dict[str, object]], review["named_targets"])
        assert selection["candidate_count"] == 2
        assert alpha_properties["matched_pollen_records"] == [
            "neotoma-pollen:pollen-alpha"
        ]
        assert alpha_properties["sampling_area_screen"] == "compact_lake_review"
        assert beta_properties["candidate_selection_reasons"] == ["named_target_review"]
        assert beta_properties["sampling_readiness_posture"] == "site_review_required"
        assert len(cast(list[str], beta_properties["sampling_missing_inputs"])) == 5
        assert named_targets[0]["registry_status"] == "matched"
        assert named_targets[1]["registry_status"] == ("not_present_in_svar_lakes")
        assert review["schema_version"] == "sweden-lake-candidate-registry-review.v2"
        assert review["source_lake_count"] == 2
        assert review["screening_eligible_lake_count"] == 2
        assert review["screening_excluded_lake_count"] == 0

        registry_path = root / "review" / "candidate_registry.geojson"
        review_path = root / "review" / "candidate_registry_review.json"
        write_sweden_lake_candidate_registry(
            registry_path=registry_path,
            review_path=review_path,
            registry=registry,
            review=review,
        )
        assert registry_path.is_file()
        assert review_path.is_file()


def test_conflicting_owner_ids_are_not_used_for_pollen_matching(tmp_path: Path) -> None:
    features = [
        _lake_feature(
            lake_id="shared", name="Alpha", longitude=14.0, latitude=57.0, area_km2=1
        ),
        _lake_feature(
            lake_id="shared", name="Beta", longitude=15.0, latitude=57.0, area_km2=1
        ),
        _lake_feature(
            lake_id="unique", name="Gamma", longitude=14.01, latitude=57.0, area_km2=1
        ),
    ]
    pollen = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [14.0, 57.0]},
                "properties": {
                    "country": "Sweden",
                    "layer_key": "test",
                    "record_id": "p1",
                },
            }
        ],
    }
    (tmp_path / "pollen.json").write_text(json.dumps(pollen))
    for rows in (features, features[::-1]):
        (tmp_path / "svar.json").write_text(
            json.dumps({"type": "FeatureCollection", "features": rows})
        )
        registry, review = build_sweden_lake_candidate_registry(
            svar_geojson_path=tmp_path / "svar.json",
            pollen_geojson_paths=[tmp_path / "pollen.json"],
            generated_on="2026-01-01",
            named_targets=[],
        )
        assert registry["features"] == []
        assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1
        assert (
            review["owner_reconciliation"]["owner_posture_counts"][
                "conflicting_registry_id"
            ]
            == 2
        )
        assert review["owner_reconciliation"]["conflicting_location_id_count"] == 1
        assert "Alpha" not in json.dumps(review)
        assert "Beta" not in json.dumps(review)
        assert "shared" not in json.dumps(review)


def test_equidistant_centres_are_unresolved_without_comparing_dicts(
    tmp_path: Path,
) -> None:
    rows = [
        _lake_feature(
            lake_id=identity, name=name, longitude=14.0, latitude=57.0, area_km2=1
        )
        for identity, name in (("a", "A"), ("b", "B"))
    ]
    (tmp_path / "svar.json").write_text(
        json.dumps({"type": "FeatureCollection", "features": rows})
    )
    (tmp_path / "pollen.json").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [14.0, 57.0]},
                        "properties": {
                            "country": "Sweden",
                            "layer_key": "test",
                            "record_id": "p1",
                        },
                    }
                ],
            }
        )
    )
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=tmp_path / "svar.json",
        pollen_geojson_paths=[tmp_path / "pollen.json"],
        generated_on="2026-01-01",
        named_targets=[],
    )
    assert registry["features"] == []
    assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1


def test_missing_id_nearest_owner_is_not_reassigned(tmp_path: Path) -> None:
    missing = _lake_feature(
        lake_id="missing", name="Nearest", longitude=14.0, latitude=57.0, area_km2=1
    )
    missing["properties"].update(
        {"sjoid": None, "record_id": None, "sj_uuid": "uuid-1"}
    )
    second = _lake_feature(
        lake_id="known", name="Nearby", longitude=14.01, latitude=57.0, area_km2=1
    )
    pollen = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [14.0, 57.0]},
                "properties": {
                    "country": "Sweden",
                    "layer_key": "test",
                    "record_id": "p1",
                },
            }
        ],
    }
    (tmp_path / "pollen.json").write_text(json.dumps(pollen))
    for rows in ([missing, second], [second, missing]):
        (tmp_path / "svar.json").write_text(
            json.dumps({"type": "FeatureCollection", "features": rows})
        )
        registry, review = build_sweden_lake_candidate_registry(
            svar_geojson_path=tmp_path / "svar.json",
            pollen_geojson_paths=[tmp_path / "pollen.json"],
            generated_on="2026-01-01",
            named_targets=[],
        )
        assert registry["features"] == []
        assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1
        assert "uuid-1" not in json.dumps(review)


def test_missing_name_and_id_still_block_nearest_match(tmp_path: Path) -> None:
    missing = _lake_feature(
        lake_id="missing", name="", longitude=14.0, latitude=57.0, area_km2=1
    )
    missing["properties"].update(
        {"sjoid": None, "record_id": None, "sj_uuid": "private-uuid"}
    )
    other = _lake_feature(
        lake_id="known", name="Nearby", longitude=14.01, latitude=57.0, area_km2=1
    )
    (tmp_path / "svar.json").write_text(
        json.dumps({"type": "FeatureCollection", "features": [missing, other]})
    )
    (tmp_path / "pollen.json").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [14.0, 57.0]},
                        "properties": {
                            "country": "Sweden",
                            "layer_key": "test",
                            "record_id": "private-pollen",
                        },
                    }
                ],
            }
        )
    )
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=tmp_path / "svar.json",
        pollen_geojson_paths=[tmp_path / "pollen.json"],
        generated_on="2026-01-01",
        named_targets=[],
    )
    assert registry["features"] == []
    assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1
    assert "private-uuid" not in json.dumps(review)
    assert "private-pollen" not in json.dumps(review)


def test_distinct_symmetric_and_nearly_equidistant_centres(tmp_path: Path) -> None:
    def feature(identity: str, longitude: float) -> dict[str, object]:
        result = _lake_feature(
            lake_id=identity,
            name=identity,
            longitude=longitude,
            latitude=0.0,
            area_km2=1,
        )
        result["geometry"] = {"type": "Point", "coordinates": [longitude, 0.0]}
        return result

    (tmp_path / "pollen.json").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [0.0, 0.0]},
                        "properties": {
                            "country": "Sweden",
                            "layer_key": "test",
                            "record_id": "p1",
                        },
                    }
                ],
            }
        )
    )
    for offset, expected_count in ((0.0, 0), (1e-12, 0), (1e-6, 1)):
        rows = [feature("west", -0.01), feature("east", 0.01 + offset)]
        for ordered in (rows, rows[::-1]):
            (tmp_path / "svar.json").write_text(
                json.dumps({"type": "FeatureCollection", "features": ordered})
            )
            registry, review = build_sweden_lake_candidate_registry(
                svar_geojson_path=tmp_path / "svar.json",
                pollen_geojson_paths=[tmp_path / "pollen.json"],
                generated_on="2026-01-01",
                named_targets=[],
            )
            assert len(registry["features"]) == expected_count
            assert (
                review["owner_reconciliation"]["unresolved_pollen_count"]
                == 1 - expected_count
            )


def test_tie_margin_brackets_floating_point_distance_difference() -> None:
    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        _match_pollen_points,
    )

    def lake(identity: str, longitude: float):
        return {
            "lake_id": identity,
            "name_key": identity,
            "latitude": 0.0,
            "longitude": longitude,
            "source_geometry_type": "Point",
            "feature": {},
            "properties": {},
        }

    point = {"latitude": 0.0, "longitude": 0.0, "source_record": "p"}
    for delta, unresolved_expected in ((0.0, True), (1e-12, True), (1e-9, False)):
        rows = [lake("west", -0.01), lake("east", 0.01 + delta)]
        for ordered in (rows, rows[::-1]):
            matches, unresolved = _match_pollen_points(
                ordered, [point], {"east", "west"}
            )
            assert bool(unresolved) is unresolved_expected
            assert bool(matches) is not unresolved_expected
