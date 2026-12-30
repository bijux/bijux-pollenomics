from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.map_document.static_assets import (
    write_static_atlas_assets,
)
from bijux_pollenomics.reporting.map_document.static_assets import retained
from bijux_pollenomics.reporting.map_document.static_assets.asset_inventory import (
    normalize_asset_inventory,
)

from .fixtures.layers import build_point_layers, build_polygon_layers


def _candidate(root: Path) -> tuple[str, Path]:
    assets = write_static_atlas_assets(
        root,
        slug="nordic",
        version="v66",
        point_layers=build_point_layers(),
        polygon_layers=build_polygon_layers(),
    )
    return hashlib.sha256(
        assets.manifest_path.read_bytes()
    ).hexdigest(), assets.asset_paths[0]


def test_retained_reader_reconstructs_pinned_layers(tmp_path: Path) -> None:
    manifest_sha, _ = _candidate(tmp_path)
    actual = retained.read_retained_atlas(
        tmp_path / "nordic_map_assets.json", manifest_sha256=manifest_sha
    )
    assert (actual.scope_slug, actual.version) == ("nordic", "v66")
    assert actual.build_id.startswith("atlas-")
    assert [layer["key"] for layer in actual.point_layers] == ["pollen-sites"]
    assert [layer["key"] for layer in actual.polygon_layers] == ["country-boundaries"]
    assert len(actual.point_layers[0]["features"]) == 2
    assert actual.details == actual.signals == actual.edges == actual.sequences == []


def test_retained_reader_rejects_unpinned_or_modified_inputs(tmp_path: Path) -> None:
    manifest_sha, chunk = _candidate(tmp_path)
    with pytest.raises(ValueError, match="manifest differs"):
        retained.read_retained_atlas(
            tmp_path / "nordic_map_assets.json", manifest_sha256="0" * 64
        )
    chunk.write_bytes(chunk.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="script differs"):
        retained.read_retained_atlas(
            tmp_path / "nordic_map_assets.json", manifest_sha256=manifest_sha
        )


@pytest.mark.parametrize(
    "name",
    [
        "../outside.js",
        "/outside.js",
        "subdir/chunk.js",
        "..\\outside.js",
        "C:outside.js",
        ".",
        "..",
    ],
)
def test_retained_reader_refuses_legacy_asset_paths_outside_atlas(
    tmp_path: Path, name: str
) -> None:
    _candidate(tmp_path)
    manifest_path = tmp_path / "nordic_map_assets.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["assets"] = normalize_asset_inventory(manifest["assets"])
    manifest["assets"][0]["path"] = name
    data = json.dumps(manifest).encode()
    manifest_path.write_bytes(data)
    with pytest.raises(ValueError, match="asset path is not a basename"):
        retained.read_retained_atlas(
            manifest_path, manifest_sha256=hashlib.sha256(data).hexdigest()
        )


def test_retained_reader_rechecks_each_script_after_decoding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest_sha, chunk = _candidate(tmp_path)
    original = retained.read_regular_file
    visits = 0

    def changed_after_first_read(path: Path, *, max_bytes: int) -> bytes:
        nonlocal visits
        body = original(path, max_bytes=max_bytes)
        if path == chunk:
            visits += 1
            if visits == 2:
                return body + b"changed"
        return body

    monkeypatch.setattr(retained, "read_regular_file", changed_after_first_read)
    with pytest.raises(ValueError, match="changed during capture"):
        retained.read_retained_atlas(
            tmp_path / "nordic_map_assets.json", manifest_sha256=manifest_sha
        )


def test_captured_sources_can_be_rechecked_after_downstream_work(
    tmp_path: Path,
) -> None:
    manifest_sha, chunk = _candidate(tmp_path)
    atlas = retained.read_retained_atlas(
        tmp_path / "nordic_map_assets.json", manifest_sha256=manifest_sha
    )
    atlas.verify_sources()
    chunk.write_bytes(chunk.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="changed during capture"):
        atlas.verify_sources()
