"""Source-derived refusal membership is independent of atlas presentation."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import socket
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.landclim.time_windows.atlas_source import (
    capture_landclim_atlas_source,
)
from bijux_pollenomics.collection.sources.neotoma.context_points.source_capture import (
    NeotomaSiteSourceCapture,
)
from bijux_pollenomics.reporting.modeled_context.contracts import (
    LANDCLIM_TEMPORAL_LAYER_KEY,
)
from bijux_pollenomics.reporting.modeled_context.publication_projection import (
    project_modeled_context_layers,
)
from bijux_pollenomics.reporting.modeled_context.refusal_capture import (
    classify_landclim_refusals,
    has_modeled_rows,
    verify_rendered_refusals,
    verify_source_correspondence,
)
from tests.support.repository import REPOSITORY_ROOT


def test_source_inventory_matches_retained_rows_and_refuses_tampering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reconstruct selected rows from pinned source without acquiring new data."""
    root = tmp_path / "data"
    raw = root / "landclim/raw"
    boundaries = root / "boundaries/raw"
    raw.mkdir(parents=True)
    boundaries.mkdir(parents=True)
    original = REPOSITORY_ROOT / "data"
    for name in (
        "landclim_ii_reveals_results.zip",
        "landclim_ii_grid_cell_quality.xlsx",
        "landclim_sources.json",
    ):
        shutil.copyfile(original / "landclim/raw" / name, raw / name)
    sources = []
    for name in (
        "source_manifest.json",
        "sweden.geojson",
        "norway.geojson",
        "finland.geojson",
        "denmark.geojson",
    ):
        path = boundaries / name
        shutil.copyfile(original / "boundaries/raw" / name, path)
        sources.append(
            (path, hashlib.sha256(path.read_bytes()).hexdigest(), 4 * 1024 * 1024)
        )
    source = NeotomaSiteSourceCapture(b"", tuple(sources))

    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("retained source must not acquire data")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    archive = raw / "landclim_ii_reveals_results.zip"
    quality = raw / "landclim_ii_grid_cell_quality.xlsx"
    with pytest.raises(ValueError, match="qualified source receipt"):
        capture_landclim_atlas_source(
            root,
            archive_sha256="0" * 64,
            quality_sha256=hashlib.sha256(quality.read_bytes()).hexdigest(),
            boundary_sources=source.sources,
            scratch_root=tmp_path,
        )
    receipt = raw / "landclim_sources.json"
    receipt_bytes = receipt.read_bytes()
    receipt.write_bytes(receipt_bytes + b" ")
    with pytest.raises(ValueError, match="qualified edition"):
        capture_landclim_atlas_source(
            root,
            archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
            quality_sha256=hashlib.sha256(quality.read_bytes()).hexdigest(),
            boundary_sources=source.sources,
            scratch_root=tmp_path,
        )
    receipt.write_bytes(receipt_bytes)
    with pytest.raises(ValueError, match="boundary source inventory"):
        capture_landclim_atlas_source(
            root,
            archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
            quality_sha256=hashlib.sha256(quality.read_bytes()).hexdigest(),
            boundary_sources=source.sources[:-1],
            scratch_root=tmp_path,
        )
    captured = capture_landclim_atlas_source(
        root,
        archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        quality_sha256=hashlib.sha256(quality.read_bytes()).hexdigest(),
        boundary_sources=source.sources,
        scratch_root=tmp_path,
    )
    inventory = classify_landclim_refusals(captured)
    assert len(inventory.records) == 1875
    assert len(inventory.zero_mass_ids) == 5
    assert len(inventory.no_pollen_ids) == 307
    document = json.loads(
        (
            original / "landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
        ).read_bytes()
    )
    layer = {"key": LANDCLIM_TEMPORAL_LAYER_KEY, "geojson": document}
    layers: Any = [layer]
    verify_source_correspondence(inventory, layers)
    styled = deepcopy(layers)
    styled_feature = next(
        feature
        for feature in styled[0]["geojson"]["features"]
        if feature["properties"].get("dataset_id") == "937075"
    )
    styled_feature["properties"]["color"] = "#123456"
    verify_source_correspondence(inventory, styled)
    misowned = deepcopy(layers)
    misowned[0]["key"] = "different-layer"
    with pytest.raises(ValueError, match="layer identity"):
        verify_source_correspondence(inventory, misowned)
    for replacement in (None, "different-dataset"):
        missing_identity = deepcopy(layers)
        for feature in missing_identity[0]["geojson"]["features"]:
            props = feature["properties"]
            if props.get("dataset_id") == "937075":
                if replacement is None:
                    del props["dataset_id"]
                else:
                    props["dataset_id"] = replacement
        assert has_modeled_rows(missing_identity)
        with pytest.raises(ValueError, match="source membership"):
            verify_source_correspondence(inventory, missing_identity)
    projected = project_modeled_context_layers(layers)
    verify_rendered_refusals(inventory, projected)
    restored = verify_source_correspondence(inventory, projected)
    assert project_modeled_context_layers(restored) == projected
    # Raw source rows are admissible before rendering, but a rendered layer
    # must expose every source-qualified no-pollen refusal as unavailable.
    raw_unavailable = deepcopy(projected)
    index = next(
        index
        for index, feature in enumerate(layers[0]["geojson"]["features"])
        if feature["properties"].get("record_id") in inventory.no_pollen_ids
    )
    raw_unavailable[0]["geojson"]["features"][index] = deepcopy(
        layers[0]["geojson"]["features"][index]
    )
    verify_source_correspondence(inventory, raw_unavailable)
    with pytest.raises(ValueError, match="rendered refusal inventory"):
        verify_rendered_refusals(inventory, raw_unavailable)
    wrong_unavailable = deepcopy(projected)
    wrong_unavailable[0]["geojson"]["features"][index]["properties"][
        "publication_value_posture"
    ] = "invalid_zero_mass_replaced_with_null"
    with pytest.raises(ValueError, match="rendered refusal inventory"):
        verify_rendered_refusals(inventory, wrong_unavailable)
    bad: Any = deepcopy(projected)
    target = next(
        f
        for f in bad[0]["geojson"]["features"]
        if f["properties"]["record_id"] in inventory.zero_mass_ids
    )
    target["properties"].pop("publication_value_posture")
    with pytest.raises(ValueError, match="rendered refusal inventory"):
        verify_rendered_refusals(inventory, bad)
    tampered = deepcopy(layers)
    feature = next(
        f
        for f in tampered[0]["geojson"]["features"]
        if f["properties"].get("dataset_id") == "937075"
    )
    feature["properties"]["quality_class"] = (
        "high"
        if feature["properties"]["quality_class"] == "no_pollen_data"
        else "no_pollen_data"
    )
    with pytest.raises(ValueError, match="science differs"):
        verify_source_correspondence(inventory, tampered)
    archive.write_bytes(archive.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="source changed"):
        inventory.verify_sources()
