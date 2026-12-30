from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.context_points.source_capture import (
    capture_neotoma_site_source,
)
from bijux_pollenomics.reporting.bundles.atlas_bundle import neotoma_refresh
from bijux_pollenomics.reporting.bundles.atlas_bundle.neotoma_refresh import (
    build_neotoma_site_atlas_candidate,
)
from bijux_pollenomics.reporting.map_document.static_assets import (
    write_static_atlas_assets,
)
from tests.unit.collection.sources.neotoma.context_points.test_source_capture import (
    _source,
)

from .test_neotoma_site_context import _retained


def _inputs(root: Path) -> dict[str, object]:
    prior = root / "prior"
    prior.mkdir()
    (root / "artifacts").mkdir()
    data, raw_sha, boundary_sha = _source(root)
    capture = capture_neotoma_site_source(
        data, raw_sha256=raw_sha, boundary_manifest_sha256=boundary_sha
    )
    compact = json.loads(capture.compact_bytes)
    source = root / "compact.geojson"
    source.write_bytes(capture.compact_bytes)
    retained = _retained(compact)[:1]
    retained[0]["features"][0]["popup_rows"] = compact["features"][0]["properties"][
        "popup_rows"
    ]
    atlas = write_static_atlas_assets(
        prior,
        slug="nordic",
        version="v66",
        point_layers=retained,
        polygon_layers=[],
    )
    return {
        "repository_root": root,
        "retained_manifest": atlas.manifest_path,
        "retained_manifest_sha256": hashlib.sha256(
            atlas.manifest_path.read_bytes()
        ).hexdigest(),
        "compact_path": source,
        "compact_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_data_root": data,
        "raw_site_sha256": raw_sha,
        "boundary_manifest_sha256": boundary_sha,
        "expected_zero_mass_ids": frozenset(),
        "output_root": root / "artifacts" / "candidate",
        "generated_on": "2026-12-26",
    }


def test_candidate_owns_new_tree_and_records_refusal_scope(tmp_path: Path) -> None:
    inputs = _inputs(tmp_path)
    output = build_neotoma_site_atlas_candidate(**inputs)
    receipt = json.loads((output / "candidate-receipt.json").read_bytes())
    assert (output / "nordic_map.html").is_file()
    assert receipt["source_rights_or_scientific_admission_asserted"] is False
    assert receipt["atomic_input_snapshot_attested"] is False
    assert receipt["compact_source_replayed_from_pinned_buffers"] is True
    assert receipt["zero_mass_refused_record_ids"] == []
    with pytest.raises(FileExistsError):
        build_neotoma_site_atlas_candidate(**inputs)


def test_candidate_refuses_changed_compact_or_wrong_refusal_inventory(
    tmp_path: Path,
) -> None:
    inputs = _inputs(tmp_path)
    inputs["compact_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="declared identity"):
        build_neotoma_site_atlas_candidate(**inputs)
    inputs["compact_sha256"] = hashlib.sha256(
        Path(inputs["compact_path"]).read_bytes()
    ).hexdigest()
    inputs["expected_zero_mass_ids"] = frozenset({"missing"})
    with pytest.raises(ValueError, match="refusal inventory"):
        build_neotoma_site_atlas_candidate(**inputs)
    assert not (tmp_path / "artifacts" / "candidate").exists()


def test_candidate_refuses_noncanonical_calendar_date(tmp_path: Path) -> None:
    inputs = _inputs(tmp_path)
    inputs["generated_on"] = "20261226"
    with pytest.raises(ValueError, match="ISO calendar date"):
        build_neotoma_site_atlas_candidate(**inputs)
    assert not (tmp_path / "artifacts" / "candidate").exists()


def test_candidate_does_not_publish_when_source_changes_during_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = _inputs(tmp_path)
    original = neotoma_refresh.write_static_atlas_assets

    def change_retained_input(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)
        manifest = Path(inputs["retained_manifest"])
        manifest.write_bytes(manifest.read_bytes() + b"changed")
        return result

    monkeypatch.setattr(
        neotoma_refresh, "write_static_atlas_assets", change_retained_input
    )
    with pytest.raises(ValueError, match="manifest changed"):
        build_neotoma_site_atlas_candidate(**inputs)
    assert not (tmp_path / "artifacts" / "candidate").exists()
    assert (tmp_path / "artifacts" / ".candidate.staging").is_dir()


def test_candidate_refuses_changed_ui_asset_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = _inputs(tmp_path)
    original = neotoma_refresh.copy_map_assets

    def corrupt_copy(staging: Path) -> Path:
        destination = original(staging)
        asset = next(path for path in destination.rglob("*") if path.is_file())
        asset.write_bytes(asset.read_bytes() + b"changed")
        return destination

    monkeypatch.setattr(neotoma_refresh, "copy_map_assets", corrupt_copy)
    with pytest.raises(ValueError, match="Copied map asset bytes differ"):
        build_neotoma_site_atlas_candidate(**inputs)
    assert not (tmp_path / "artifacts" / "candidate").exists()


def test_candidate_refuses_raw_change_during_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = _inputs(tmp_path)
    original = neotoma_refresh.write_static_atlas_assets

    def change_raw(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)
        raw = Path(inputs["source_data_root"]) / "neotoma/raw/neotoma_pollen_sites.json"
        raw.write_bytes(raw.read_bytes() + b" ")
        return result

    monkeypatch.setattr(neotoma_refresh, "write_static_atlas_assets", change_raw)
    with pytest.raises(ValueError, match="site source changed"):
        build_neotoma_site_atlas_candidate(**inputs)
    assert not (tmp_path / "artifacts" / "candidate").exists()
