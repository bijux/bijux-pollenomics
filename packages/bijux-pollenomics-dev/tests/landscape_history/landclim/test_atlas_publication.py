"""Check deterministic source-bound atlas publication and output custody."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.atlas_publication import (
    publish,
    verify_published,
)


def test_published_layers_replay_and_detect_tampering() -> None:
    root = Path(__file__).resolve().parents[5]
    with TemporaryDirectory(
        prefix="atlas-publication-", dir=root / "artifacts"
    ) as parent:
        first = Path(parent) / "first"
        second = Path(parent) / "second"
        publish(root, first)
        publish(root, second)
        names = {item.name for item in first.iterdir()}
        assert names == {item.name for item in second.iterdir()}
        assert all(
            (first / name).read_bytes() == (second / name).read_bytes()
            for name in names
        )
        manifest = json.loads((first / "layer-manifest.json").read_bytes())
        assert manifest["support"] == {
            "published_grid_cells": 26,
            "native_windows": 25,
            "site_metadata_records": 2,
        }
        source = "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
        blob = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", f"HEAD:{source}"], text=True
        ).strip()
        change = subprocess.check_output(
            ["git", "-C", str(root), "log", "-1", "--format=%H", "HEAD", "--", source],
            text=True,
        ).strip()
        assert manifest["source_blob_oid"] == blob
        assert manifest["source_last_change_commit"] == change
        assert "unresolved" in manifest["independent_validation"]
        assert manifest["layers"]["kk10"]["status"] == "unavailable"
        assert manifest["layers"]["waterbodies"]["status"] == "unavailable"
        assert manifest["layers"]["local_fits"]["status"] == "unavailable"
        (first / "atlas-data.js").write_text("altered", encoding="utf-8")
        with pytest.raises(ValueError, match="differs from its manifest"):
            verify_published(first)
        with pytest.raises(ValueError, match="new path"):
            publish(root, second)
