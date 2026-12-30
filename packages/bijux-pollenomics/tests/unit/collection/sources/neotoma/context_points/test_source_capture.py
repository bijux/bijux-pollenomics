from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.context_points.source_capture import (
    capture_neotoma_site_source,
)
from tests.support.context_data.boundaries import write_synthetic_boundary_manifest


def _source(root: Path) -> tuple[Path, str, str]:
    data = root / "data"
    boundary = data / "boundaries/raw"
    boundary.mkdir(parents=True)
    for name, code, west, south in (
        ("denmark", "DNK", 9.0, 54.0),
        ("finland", "FIN", 24.0, 60.0),
        ("norway", "NOR", 4.0, 58.0),
        ("sweden", "SWE", 14.0, 55.0),
    ):
        payload = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ADM0_A3": code},
                    "geometry": {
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
                    },
                }
            ],
        }
        (boundary / f"{name}.geojson").write_text(json.dumps(payload))
    write_synthetic_boundary_manifest(boundary)
    raw = data / "neotoma/raw/neotoma_pollen_sites.json"
    raw.parent.mkdir(parents=True)
    raw.write_text(
        json.dumps(
            {
                "rows": [
                    {
                        "siteid": 12,
                        "sitename": "Example",
                        "geopolitical": [{"country": "Sweden"}],
                        "geography": '{"type":"Point","coordinates":[14.5,55.5]}',
                        "collectionunits": [
                            {"datasets": [{"datasetid": 1, "datasettype": "pollen"}]}
                        ],
                    }
                ]
            }
        )
    )
    return (
        data,
        hashlib.sha256(raw.read_bytes()).hexdigest(),
        hashlib.sha256((boundary / "source_manifest.json").read_bytes()).hexdigest(),
    )


def test_replay_binds_raw_and_boundary_inputs(tmp_path: Path) -> None:
    data, raw_sha, boundary_sha = _source(tmp_path)
    capture = capture_neotoma_site_source(
        data, raw_sha256=raw_sha, boundary_manifest_sha256=boundary_sha
    )
    assert (
        json.loads(capture.compact_bytes)["features"][0]["properties"]["record_id"]
        == "12"
    )
    capture.verify_sources()
    path = data / "boundaries/raw/sweden.geojson"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="changed during candidate build"):
        capture.verify_sources()


def test_replay_refuses_unpinned_raw_and_changed_boundary(tmp_path: Path) -> None:
    data, raw_sha, boundary_sha = _source(tmp_path)
    with pytest.raises(ValueError, match="raw inventory differs"):
        capture_neotoma_site_source(
            data, raw_sha256="0" * 64, boundary_manifest_sha256=boundary_sha
        )
    path = data / "boundaries/raw/sweden.geojson"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="digest mismatch"):
        capture_neotoma_site_source(
            data, raw_sha256=raw_sha, boundary_manifest_sha256=boundary_sha
        )


def test_replay_refuses_non_object_rows_without_dropping_valid_sites(
    tmp_path: Path,
) -> None:
    data, _, boundary_sha = _source(tmp_path)
    raw_path = data / "neotoma/raw/neotoma_pollen_sites.json"
    payload = json.loads(raw_path.read_bytes())
    payload["rows"].append(None)
    raw_path.write_text(json.dumps(payload))
    digest = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="only object rows"):
        capture_neotoma_site_source(
            data, raw_sha256=digest, boundary_manifest_sha256=boundary_sha
        )
