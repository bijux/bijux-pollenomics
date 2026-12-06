"""Static chunk budgets are enforced before writing an excess asset."""

from pathlib import Path

import pytest

from bijux_pollenomics.reporting.map_document.static_assets import writer
from bijux_pollenomics.reporting.map_document.static_assets.models import (
    StaticAtlasAssets,
)

from .fixtures.layers import build_point_layers, build_polygon_layers


def _build(root: Path) -> StaticAtlasAssets:
    return writer.write_static_atlas_assets(
        root,
        slug="nordic",
        version="v66",
        point_layers=build_point_layers(),
        polygon_layers=build_polygon_layers(),
    )


def test_byte_budget_accepts_exact_total_and_refuses_before_excess_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline = tmp_path / "baseline"
    exact = tmp_path / "exact"
    limited = tmp_path / "limited"
    one_below = tmp_path / "one-below"
    for root in (baseline, exact, limited, one_below):
        root.mkdir()
    expected = _build(baseline)
    sizes = [path.stat().st_size for path in expected.asset_paths]
    assert len(sizes) > 2
    monkeypatch.setattr(writer, "ATLAS_STATIC_ASSETS_MAX_BYTES", sum(sizes))
    actual = _build(exact)
    assert actual.manifest["build_id"] == expected.manifest["build_id"]
    assert [p.read_bytes() for p in actual.asset_paths] == [
        p.read_bytes() for p in expected.asset_paths
    ]
    monkeypatch.setattr(writer, "ATLAS_STATIC_ASSETS_MAX_BYTES", sum(sizes) - 1)
    with pytest.raises(ValueError, match="assets exceed their total byte budget"):
        _build(one_below)
    assert {p.name for p in one_below.iterdir()} == {
        p.name for p in expected.asset_paths[:-1]
    }
    monkeypatch.setattr(writer, "ATLAS_STATIC_ASSETS_MAX_BYTES", sum(sizes[:2]))
    with pytest.raises(ValueError, match="assets exceed their total byte budget"):
        _build(limited)
    assert {p.name for p in limited.iterdir()} == {
        p.name for p in expected.asset_paths[:2]
    }


def test_file_budget_refuses_before_any_chunk_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline, exact, limited = (
        tmp_path / "baseline",
        tmp_path / "exact",
        tmp_path / "limited",
    )
    baseline.mkdir()
    exact.mkdir()
    limited.mkdir()
    expected = _build(baseline)
    monkeypatch.setattr(
        writer, "ATLAS_STATIC_ASSETS_MAX_FILES", len(expected.asset_paths)
    )
    actual = _build(exact)
    assert actual.manifest["build_id"] == expected.manifest["build_id"]
    assert [p.read_bytes() for p in actual.asset_paths] == [
        p.read_bytes() for p in expected.asset_paths
    ]
    monkeypatch.setattr(
        writer, "ATLAS_STATIC_ASSETS_MAX_FILES", len(expected.asset_paths) - 1
    )
    with pytest.raises(ValueError, match="asset count exceeds its budget"):
        _build(limited)
    assert list(limited.iterdir()) == []


def test_single_chunk_budget_refuses_before_write_and_preserves_other_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline, limited = tmp_path / "baseline", tmp_path / "limited"
    baseline.mkdir()
    limited.mkdir()
    expected = _build(baseline)
    sentinel = limited / "existing-evidence.txt"
    sentinel.write_bytes(b"keep")
    monkeypatch.setattr(
        writer, "ATLAS_CHUNK_MAX_BYTES", expected.asset_paths[0].stat().st_size - 1
    )
    with pytest.raises(ValueError, match="chunk exceeds its byte budget"):
        _build(limited)
    assert list(limited.iterdir()) == [sentinel]
    assert sentinel.read_bytes() == b"keep"
