from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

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


def _inputs(
    root: Path, polygon_layers: list[dict[str, object]] | None = None
) -> dict[str, Any]:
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
        polygon_layers=polygon_layers or [],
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


def test_retained_candidate_rendering_does_not_acquire_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import socket

    inputs = _inputs(tmp_path)

    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("retained rendering attempted network access")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    output = build_neotoma_site_atlas_candidate(**inputs)
    assert (output / "nordic_map.html").is_file()


def test_candidate_round_trips_projected_modeled_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reopen a retained projection and verify the final emitted refusal layer."""
    from bijux_pollenomics.reporting.modeled_context.contracts import (
        LANDCLIM_TEMPORAL_LAYER_KEY,
    )
    from bijux_pollenomics.reporting.modeled_context.metric_families import (
        EXACT_TAXON_KEYS,
    )
    from tests.support.repository import REPOSITORY_ROOT

    document = json.loads(
        (
            REPOSITORY_ROOT
            / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
        ).read_bytes()
    )
    layer = {"key": LANDCLIM_TEMPORAL_LAYER_KEY, "geojson": document}
    refusals = set()
    for feature in document["features"]:
        props = feature["properties"]
        if props.get("dataset_id") != "937075":
            continue
        values = props["reconstruction_values"]
        if props["quality_class"] != "no_pollen_data" and all(
            type(values.get(key)) in (int, float) and values[key] == 0
            for key in EXACT_TAXON_KEYS
        ):
            refusals.add(props["record_id"])
    assert len(refusals) == 5
    import shutil
    import socket
    import sys

    old_source = _source

    def source_with_retained_landclim(root: Path) -> tuple[Path, str, str]:
        data_root, _, _ = old_source(root)
        boundary_root = data_root / "boundaries/raw"
        original_data = REPOSITORY_ROOT / "data"
        for name in (
            "source_manifest.json",
            "sweden.geojson",
            "norway.geojson",
            "finland.geojson",
            "denmark.geojson",
        ):
            shutil.copyfile(
                original_data / "boundaries/raw" / name, boundary_root / name
            )
        landclim = data_root / "landclim/raw"
        landclim.mkdir(parents=True)
        for name in (
            "landclim_ii_reveals_results.zip",
            "landclim_ii_grid_cell_quality.xlsx",
            "landclim_sources.json",
        ):
            shutil.copyfile(original_data / "landclim/raw" / name, landclim / name)
        raw = data_root / "neotoma/raw/neotoma_pollen_sites.json"
        neotoma = json.loads(raw.read_bytes())
        neotoma["rows"][0]["geography"] = '{"type":"Point","coordinates":[15.0,60.0]}'
        raw.write_text(json.dumps(neotoma))
        return (
            data_root,
            hashlib.sha256(raw.read_bytes()).hexdigest(),
            hashlib.sha256(
                (boundary_root / "source_manifest.json").read_bytes()
            ).hexdigest(),
        )

    monkeypatch.setattr(sys.modules[__name__], "_source", source_with_retained_landclim)
    inputs = _inputs(tmp_path, [layer])
    data_root = Path(inputs["source_data_root"])
    archive = data_root / "landclim/raw/landclim_ii_reveals_results.zip"
    quality = data_root / "landclim/raw/landclim_ii_grid_cell_quality.xlsx"
    inputs["expected_zero_mass_ids"] = frozenset(refusals)
    inputs["landclim_archive_sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    inputs["landclim_quality_sha256"] = hashlib.sha256(quality.read_bytes()).hexdigest()

    def no_network(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("retained rendering attempted network access")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    output = build_neotoma_site_atlas_candidate(**inputs)
    receipt = json.loads((output / "candidate-receipt.json").read_bytes())
    assert set(receipt["zero_mass_refused_record_ids"]) == refusals
    assert (
        receipt["modeled_refusal_source"]["archive_sha256"]
        == inputs["landclim_archive_sha256"]
    )
    inputs["output_root"] = tmp_path / "artifacts" / "missing-pins"
    without_pins = {k: v for k, v in inputs.items() if not k.startswith("landclim_")}
    with pytest.raises(
        ValueError, match="require landclim_archive_sha256 and landclim_quality_sha256"
    ):
        build_neotoma_site_atlas_candidate(**without_pins)
    assert not Path(inputs["output_root"]).exists()

    inputs["output_root"] = tmp_path / "artifacts" / "stale"
    original_write = neotoma_refresh.write_static_atlas_assets

    def change_modeled_source(*args: Any, **kwargs: Any) -> Any:
        result = original_write(*args, **kwargs)
        archive.write_bytes(archive.read_bytes() + b"changed")
        return result

    monkeypatch.setattr(
        neotoma_refresh, "write_static_atlas_assets", change_modeled_source
    )
    with pytest.raises(ValueError, match="LandClim modeled source changed"):
        build_neotoma_site_atlas_candidate(**inputs)
    assert not Path(inputs["output_root"]).exists()


def test_candidate_requires_source_pins_for_governed_empty_landclim_layer(
    tmp_path: Path,
) -> None:
    layer = {
        "key": "landclim-reveals-temporal-grid",
        "geojson": {"type": "FeatureCollection", "features": []},
    }
    inputs = _inputs(tmp_path, [layer])
    with pytest.raises(ValueError, match="require landclim_archive_sha256"):
        build_neotoma_site_atlas_candidate(**inputs)
    assert not Path(inputs["output_root"]).exists()
