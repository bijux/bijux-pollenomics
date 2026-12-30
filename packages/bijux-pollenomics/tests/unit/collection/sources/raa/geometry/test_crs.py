"""Declared EPSG identity is verified against source WKT, not a label alone."""

import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
from typing import Any, cast

from pyproj import CRS, Transformer
import pytest

from bijux_pollenomics.collection.sources.raa.collection import _validate_raa_page_crs
from bijux_pollenomics.collection.sources.raa.geometry.crs import inspect_crs


def profile() -> dict[str, Any]:
    return {
        "metadata": {
            "gpkg_spatial_ref_sys": [
                {
                    "srs_id": 3006,
                    "organization": "EPSG",
                    "organization_coordsys_id": 3006,
                    "definition": CRS.from_epsg(3006).to_wkt(),
                }
            ]
        }
    }


def test_wkt_axes_are_not_transport_order() -> None:
    result = inspect_crs(profile())
    assert result["status"] == "declared_crs_verified"
    assert result["transport_axis_order"] == "x_easting_y_northing"
    axes = cast(list[dict[str, object]], result["declared_axis_metadata"])
    assert axes[0]["direction"] == "north"
    assert result["coordinate_transformation_performed"] is False


@pytest.mark.parametrize(
    "definition,reason",
    [
        (CRS.from_epsg(4326).to_wkt(), "source_wkt_disagrees_with_epsg3006"),
        ("source WKT", "source_wkt_unreadable"),
        (None, "source_wkt_unreadable"),
    ],
)
def test_mislabeled_or_missing_wkt(definition: str | None, reason: str) -> None:
    value = profile()
    value["metadata"]["gpkg_spatial_ref_sys"][0]["definition"] = definition
    result = inspect_crs(value)
    assert result["status"] == "refused"
    assert result["reason_codes"] == [reason]


def test_duplicate_and_missing_srs_are_explicit() -> None:
    value = profile()
    rows = value["metadata"]["gpkg_spatial_ref_sys"]
    rows.append(copy.deepcopy(rows[0]))
    assert inspect_crs(value)["reason_codes"] == ["source_srs_cardinality"]
    rows.clear()
    assert inspect_crs(value)["reason_codes"] == ["source_srs_cardinality"]


def test_retained_provider_authority_case_profile() -> None:
    """The narrower source profile is separate from OGC case-insensitive syntax."""
    supplied = os.environ.get("BIJUX_RAA_GEOPACKAGE")
    if not supplied:
        pytest.skip("retained RAÄ GeoPackage source not configured")
    path = Path(supplied)
    assert path.stat().st_size == 2291224576
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == (
            "96bbe197a84c70b64f047873ded15ce5df568198dc0794870a782decb82fed0b"
        )
    with sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True) as database:
        assert database.execute("PRAGMA user_version").fetchone() == (10400,)
        records = database.execute(
            "SELECT srs_id, organization, organization_coordsys_id, definition "
            "FROM gpkg_spatial_ref_sys WHERE srs_id=3006"
        ).fetchall()
    assert len(records) == 1
    srs_id, organization, authority_id, definition = records[0]
    assert (srs_id, organization, authority_id) == (3006, "EPSG", 3006)
    value = {
        "metadata": {
            "gpkg_spatial_ref_sys": [
                {
                    "srs_id": srs_id,
                    "organization": organization,
                    "organization_coordsys_id": authority_id,
                    "definition": definition,
                }
            ]
        }
    }
    assert inspect_crs(value)["status"] == "declared_crs_verified"
    value["metadata"]["gpkg_spatial_ref_sys"][0]["organization"] = "epsg"
    assert inspect_crs(value)["reason_codes"] == ["source_srs_authority_mismatch"]


def test_recorded_wfs_axis_order_matches_same_native_geopackage_point() -> None:
    """One same-owner witness does not certify every provider response."""
    supplied = os.environ.get("BIJUX_RAA_GEOPACKAGE")
    witness = os.environ.get("BIJUX_RAA_WFS_WITNESS")
    if not supplied or not witness:
        pytest.skip("retained RAÄ GeoPackage and WFS witness not configured")
    path = Path(supplied)
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == (
            "96bbe197a84c70b64f047873ded15ce5df568198dc0794870a782decb82fed0b"
        )
    raw = Path(witness).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "8d8c55e8a9e3af90c6f94cc4eada9ca9c0599a4f42170d05c49800ff21030b66"
    )
    response = json.loads(raw)
    _validate_raa_page_crs(response)
    assert response["crs"]["properties"]["name"] == "urn:ogc:def:crs:EPSG::4326"
    (feature,) = response["features"]
    assert feature["properties"]["lamningsnummer"] == "L1934:1"
    native_id = "14abfc36-1b5b-4903-96ab-6ba7f936c688"
    assert feature["properties"]["lamning_id"] == native_id
    assert feature["geometry"]["type"] == "Point"
    with sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True) as database:
        rows = database.execute(
            "SELECT geometri FROM point WHERE lamning_uuid=?", (native_id,)
        ).fetchall()
    assert len(rows) == 1
    (blob,) = rows[0]
    assert blob[:13] == bytes.fromhex("47500001be0b00000101000000")
    assert len(blob) == 29
    projected_xy = struct.unpack("<dd", blob[13:])
    longitude, latitude = Transformer.from_crs(3006, 4326, always_xy=True).transform(
        *projected_xy
    )
    observed_longitude, observed_latitude = feature["geometry"]["coordinates"]
    assert observed_longitude == pytest.approx(longitude, rel=0, abs=1e-6)
    assert observed_latitude == pytest.approx(latitude, rel=0, abs=1e-6)
