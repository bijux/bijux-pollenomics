"""SVAR source values must not silently lose nonzero support."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
    build_sweden_lake_candidate_registry,
)
from bijux_pollenomics.collection.sources.svar.capture import capture_svar_wfs
from bijux_pollenomics.collection.sources.svar.collection import replay_svar_data

from .test_capture import hits, page


def capture_numeric(path: Path, field: str, value: str) -> tuple[str, bytes]:
    member = f"<ms:{field}>{value}</ms:{field}>".encode()
    payload = page(("one",)).replace(
        b"<ms:AREA>0</ms:AREA>", b"<ms:VYNAMN>Test lake</ms:VYNAMN>" + member
    )

    def fetch(params: dict[str, str]) -> bytes:
        return hits(1) if params.get("RESULTTYPE") == "hits" else payload

    return capture_svar_wfs(path, fetch=fetch), payload


@pytest.mark.parametrize("field", ["AREA", "VYHOJD"])
@pytest.mark.parametrize("value", ["1e-999", "-1e-999"])
def test_nonzero_underflow_refuses_publication(
    tmp_path: Path, field: str, value: str
) -> None:
    capture = tmp_path / "capture"
    digest, payload = capture_numeric(capture, field, value)
    assert (capture / "page-000000000.xml").read_bytes() == payload
    output = tmp_path / "svar"
    with pytest.raises(ValueError, match="svar_numeric_underflow"):
        replay_svar_data(capture, output, expected_sha256=digest)
    assert not output.exists()


@pytest.mark.parametrize(
    ("value", "expected"),
    [("0", 0.0), ("0e-999999999999999999999", 0.0), ("5e-324", 5e-324), ("", None)],
)
def test_supported_area_reaches_candidate_screen(
    tmp_path: Path, value: str, expected: float | None
) -> None:
    capture = tmp_path / "capture"
    digest, _ = capture_numeric(capture, "AREA", value)
    report = replay_svar_data(capture, tmp_path / "svar", expected_sha256=digest)
    product = json.loads(report.normalized_lake_geojson_path.read_text())
    assert product["features"][0]["properties"]["area_km2"] == expected
    registry, _ = build_sweden_lake_candidate_registry(
        svar_geojson_path=report.normalized_lake_geojson_path,
        pollen_geojson_paths=[],
        generated_on="2026-01-01",
        named_targets=["Test lake"],
    )
    features = registry["features"]
    assert isinstance(features, list) and len(features) == 1
    properties = features[0]["properties"]
    assert properties["area_km2"] == expected
    assert properties["sampling_area_screen"] == (
        "mapped_area_unresolved" if expected is None else "micro_basin_review"
    )


@pytest.mark.parametrize(
    ("value", "expected"), [("-0", -0.0), ("-5e-324", -5e-324), ("", None)]
)
def test_supported_elevation_survives_replay(
    tmp_path: Path, value: str, expected: float | None
) -> None:
    capture = tmp_path / "capture"
    digest, _ = capture_numeric(capture, "VYHOJD", value)
    report = replay_svar_data(capture, tmp_path / "svar", expected_sha256=digest)
    product = json.loads(report.normalized_lake_geojson_path.read_text())
    assert product["features"][0]["properties"]["water_surface_elevation_m"] == expected
