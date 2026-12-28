"""SVAR source values must not silently lose nonzero support."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
    build_sweden_lake_candidate_registry,
)
from bijux_pollenomics.collection.sources.svar import collection
from bijux_pollenomics.collection.sources.svar.capture import capture_svar_wfs
from bijux_pollenomics.collection.sources.svar.collection import replay_svar_data

from .test_capture import hits, page


def numeric_page(field: str, value: str | None) -> bytes:
    member = b"" if value is None else f"<ms:{field}>{value}</ms:{field}>".encode()
    return page(("one",)).replace(
        b"<ms:AREA>0</ms:AREA>", b"<ms:VYNAMN>Test lake</ms:VYNAMN>" + member
    )


def capture_page(path: Path, payload: bytes) -> str:
    def fetch(params: dict[str, str]) -> bytes:
        return hits(1) if params.get("RESULTTYPE") == "hits" else payload

    return capture_svar_wfs(path, fetch=fetch)


@pytest.mark.parametrize("field", ["AREA", "VYHOJD"])
@pytest.mark.parametrize("value", ["1e-999", "-1e-999"])
def test_nonzero_underflow_refuses_publication(
    tmp_path: Path, field: str, value: str
) -> None:
    capture = tmp_path / "capture"
    payload = numeric_page(field, value)
    digest = capture_page(capture, payload)
    assert (capture / "page-000000000.xml").read_bytes() == payload
    output = tmp_path / "svar"
    with pytest.raises(ValueError, match="svar_numeric_underflow"):
        replay_svar_data(capture, output, expected_sha256=digest)
    assert not output.exists()


@pytest.mark.parametrize("field", ["AREA", "VYHOJD"])
def test_collection_preserves_wfs_capture_when_normalization_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    payload = numeric_page(field, "1e-999")
    monkeypatch.setattr(
        collection, "capture_svar_wfs", lambda path: capture_page(path, payload)
    )
    output = tmp_path / "collected"
    with pytest.raises(ValueError, match="svar_numeric_underflow"):
        collection.collect_svar_data(output, {})
    assert (output / "raw/wfs-capture/page-000000000.xml").read_bytes() == payload
    assert not (output / "normalized/sweden_lake_registry.geojson").exists()
    assert not (output / "raw/svar_lake_registry_manifest.json").exists()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0", 0.0),
        ("0e-999999999999999999999", 0.0),
        ("5e-324", 5e-324),
        ("", None),
        (None, None),
    ],
)
def test_supported_area_reaches_candidate_screen(
    tmp_path: Path, value: str | None, expected: float | None
) -> None:
    capture = tmp_path / "capture"
    digest = capture_page(capture, numeric_page("AREA", value))
    report = replay_svar_data(capture, tmp_path / "svar", expected_sha256=digest)
    product = json.loads(report.normalized_lake_geojson_path.read_text())
    native = product["features"][0]["properties"]
    assert native["area_km2"] == expected
    assert native["source_native_properties"]["AREA"] == (
        [] if value is None else [{"text": value or None, "attributes": {}}]
    )
    assert "area_unit" not in native
    registry, _ = build_sweden_lake_candidate_registry(
        svar_geojson_path=report.normalized_lake_geojson_path,
        pollen_geojson_paths=[],
        generated_on="2026-01-01",
        named_targets=["Test lake"],
    )
    features = registry["features"]
    assert isinstance(features, list) and len(features) == 1
    properties = features[0]["properties"]
    assert properties["area_km2"] is None
    assert properties["area_admission_status"] == (
        "missing" if expected is None else "unit_unverified"
    )
    assert properties["sampling_area_screen"] == "mapped_area_unresolved"
    assert properties.get("source_area_decoded_value") == expected


def test_declared_square_kilometres_preserve_subnormal_in_candidate_screen(
    tmp_path: Path,
) -> None:
    capture = tmp_path / "capture"
    digest = capture_page(capture, numeric_page("AREA", "5e-324"))
    report = replay_svar_data(capture, tmp_path / "svar", expected_sha256=digest)
    product = json.loads(report.normalized_lake_geojson_path.read_text())
    # Give the synthetic control an explicit unit. WFS replay supplies no such authority.
    product["features"][0]["properties"]["area_unit"] = "km2"
    qualified = tmp_path / "declared-unit.geojson"
    qualified.write_text(json.dumps(product))
    registry, _ = build_sweden_lake_candidate_registry(
        svar_geojson_path=qualified,
        pollen_geojson_paths=[],
        generated_on="2026-01-01",
        named_targets=["Test lake"],
    )
    features = registry["features"]
    assert isinstance(features, list) and len(features) == 1
    assert features[0]["properties"]["area_km2"] == 5e-324
    assert features[0]["properties"]["area_admission_status"] == "unit_declared"


@pytest.mark.parametrize(
    ("value", "expected"), [("-0", -0.0), ("-5e-324", -5e-324), ("", None)]
)
def test_supported_elevation_survives_replay(
    tmp_path: Path, value: str, expected: float | None
) -> None:
    capture = tmp_path / "capture"
    digest = capture_page(capture, numeric_page("VYHOJD", value))
    report = replay_svar_data(capture, tmp_path / "svar", expected_sha256=digest)
    product = json.loads(report.normalized_lake_geojson_path.read_text())
    observed = product["features"][0]["properties"]["water_surface_elevation_m"]
    assert observed == expected
    if expected is not None:
        assert math.copysign(1.0, observed) == math.copysign(1.0, expected)
