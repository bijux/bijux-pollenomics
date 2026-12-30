"""Archived WFS and normalized density must share the degree CRS policy."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources.raa import assess_raa_density_authority
from bijux_pollenomics.collection.sources.raa.collection import (
    _validate_raa_page_crs,
    fetch_raa_feature_inventory,
)
from bijux_pollenomics.reporting.context.raa import capture_raa_atlas_input_snapshot
from bijux_pollenomics.reporting.context.raa_staging import stage_raa_publication
from tests.support.context_data.raa import (
    REVIEW_INPUT_PATHS,
    inventory,
    read_json,
    write_authority_fixture,
    write_json,
    write_synthetic_review,
)


def _named(name: str) -> dict[str, object]:
    return {"type": "name", "properties": {"name": name}}


def _fixture(root: Path, role: str, crs: object, *, absent: bool = False) -> None:
    source = inventory()
    if role == "raw_inventory" and not absent:
        source["crs"] = crs
    write_authority_fixture(root, source=source)
    if role == "normalized_density" and not absent:
        path = root / REVIEW_INPUT_PATHS[role]
        density = read_json(path)
        density["crs"] = crs
        write_json(path, density)
        write_synthetic_review(root)


@pytest.mark.parametrize("role", ["raw_inventory", "normalized_density"])
@pytest.mark.parametrize("name", ["EPSG:3857", "EPSG:3006"])
def test_projected_crs_refused_by_collector_and_resealed_authority(
    tmp_path: Path, role: str, name: str
) -> None:
    crs = _named(name)
    with pytest.raises(ValueError, match="CRS"):
        _validate_raa_page_crs({"crs": crs})
    _fixture(tmp_path, role, crs)
    decision = assess_raa_density_authority(tmp_path)
    assert not decision.admitted
    assert "incompatible_degree_crs" in decision.reason_codes
    snapshot = capture_raa_atlas_input_snapshot(tmp_path)
    output = tmp_path / "report"
    output.mkdir()
    with stage_raa_publication(snapshot=snapshot, output_dir=output) as staged:
        assert set(staged.expected) == {
            "raa_atlas_input_status.json",
            "publication_manifest.json",
        }
    assert {p.name for p in (output / "context/raa").iterdir()} == set(staged.expected)


@pytest.mark.parametrize("role", ["raw_inventory", "normalized_density"])
@pytest.mark.parametrize(
    "crs", [{}, True, {"type": "name", "properties": {"name": 4326}}]
)
def test_malformed_explicit_crs_is_not_treated_as_absent(
    tmp_path: Path, role: str, crs: object
) -> None:
    with pytest.raises(ValueError, match="CRS"):
        _validate_raa_page_crs({"crs": crs})
    _fixture(tmp_path, role, crs)
    assert (
        "incompatible_degree_crs" in assess_raa_density_authority(tmp_path).reason_codes
    )


@pytest.mark.parametrize("role", ["raw_inventory", "normalized_density"])
@pytest.mark.parametrize(
    "crs", [None, _named("EPSG:4326"), _named("urn:ogc:def:crs:EPSG::4326")]
)
def test_supported_and_unspecified_crs_preserve_compatibility(
    tmp_path: Path, role: str, crs: object
) -> None:
    _validate_raa_page_crs({"crs": crs})
    _fixture(tmp_path, role, crs)
    assert assess_raa_density_authority(tmp_path).admitted


@pytest.mark.parametrize("role", ["raw_inventory", "normalized_density"])
def test_absent_crs_keeps_legacy_unverified_policy(tmp_path: Path, role: str) -> None:
    _validate_raa_page_crs({})
    _fixture(tmp_path, role, None, absent=True)
    assert assess_raa_density_authority(tmp_path).admitted


@pytest.mark.parametrize("role", ["raw_inventory", "normalized_density"])
@pytest.mark.parametrize("owner", ["feature", "geometry"])
def test_nested_projected_crs_is_not_interpreted_as_degrees(
    tmp_path: Path, role: str, owner: str
) -> None:
    source = inventory()
    if role == "raw_inventory":
        feature = source["features"][0]
        target = feature if owner == "feature" else feature["geometry"]
        target["crs"] = _named("EPSG:3857")
    write_authority_fixture(tmp_path, source=source)
    if role == "normalized_density":
        path = tmp_path / REVIEW_INPUT_PATHS[role]
        density = read_json(path)
        feature = density["features"][0]
        target = feature if owner == "feature" else feature["geometry"]
        target["crs"] = _named("EPSG:3857")
        write_json(path, density)
        write_synthetic_review(tmp_path)
    path = tmp_path / REVIEW_INPUT_PATHS[role]
    with pytest.raises(ValueError, match="CRS"):
        _validate_raa_page_crs(read_json(path))
    assert (
        "incompatible_degree_crs" in assess_raa_density_authority(tmp_path).reason_codes
    )


def test_nested_geometry_collection_cannot_override_crs() -> None:
    payload = {
        "type": "GeometryCollection",
        "geometries": [
            {
                "type": "Point",
                "coordinates": [18, 57],
                "crs": _named("EPSG:3006"),
            }
        ],
    }
    with pytest.raises(ValueError, match="CRS"):
        _validate_raa_page_crs(payload)


def test_source_property_named_crs_is_not_a_coordinate_declaration() -> None:
    _validate_raa_page_crs(
        {
            "type": "Feature",
            "properties": {"crs": "source attribute"},
            "geometry": {"type": "Point", "coordinates": [18, 57]},
        }
    )


@pytest.mark.parametrize("name", ["EPSG:4326", "urn:ogc:def:crs:EPSG::4326"])
def test_collector_and_authority_keep_longitude_latitude_order(
    tmp_path: Path, name: str
) -> None:
    source = inventory()
    source["crs"] = _named(name)
    source["features"][0]["geometry"]["coordinates"] = [18.2, 57.2]
    source["features"][1]["geometry"]["coordinates"] = [57.2, 18.2]
    source["features"][1]["properties"]["antikvariskbedomningtyp_namn"] = "Fornlämning"
    with patch(
        "bijux_pollenomics.collection.sources.raa.collection.fetch_raa_feature_page",
        return_value=source,
    ):
        captured = fetch_raa_feature_inventory()
    write_authority_fixture(tmp_path, source=captured)
    assert assess_raa_density_authority(tmp_path).admitted
    ledger = read_json(tmp_path / REVIEW_INPUT_PATHS["membership_ledger"])
    by_id = {row["native_id"]: row for row in ledger["records"]}
    assert by_id["A"]["representative_point"] == [18.2, 57.2]
    assert by_id["A"]["grid_cell"] == [18, 57]
    assert by_id["B1"]["representative_point"] == [57.2, 18.2]
    assert by_id["B1"]["reason_code"] == "representative_point_outside_sweden"
