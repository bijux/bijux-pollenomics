"""Check the study against the source records it claims to summarize."""

import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    LandClimPublishedEstimateInventory,
    read_landclim_published_inventory,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE
from bijux_pollenomics_dev.landscape_history.landclim.workflow import run

ROOT = Path(__file__).resolve().parents[5]


def test_source_correspondence_preserves_published_negative_and_no_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import source_correspondence
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells

    negatives: list[tuple[str, str, str]] = []

    def observe(
        raw: Path, *, predecessor_receipt: Path | None = None
    ) -> LandClimPublishedEstimateInventory:
        inventory = read_landclim_published_inventory(
            raw, predecessor_receipt=predecessor_receipt
        )
        negatives.extend(
            (row.cell_id, row.time_window, value.mean_token)
            for row in inventory.records
            for value in row.estimates
            if value.mean < 0
        )
        return inventory

    monkeypatch.setattr(
        source_correspondence, "read_landclim_published_inventory", observe
    )
    cells = load_cells(ROOT)
    assert sum(cell.status == "no_data" for cell in cells) == 82
    assert sum(cell.status == "invalid" for cell in cells) == 1
    source_correspondence.reconcile_published_cells(ROOT, cells)
    assert len(negatives) == 3


@pytest.mark.parametrize("mutation", ["values", "quality"])
def test_study_refuses_changed_unselected_published_cell(
    monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    target = ROOT / SOURCE
    original = target.read_bytes()
    source = json.loads(original)
    selected = [
        feature["properties"]
        for feature in source["features"]
        if feature["properties"].get("dataset_id") == "937075"
        and str(feature["properties"].get("parent_grid_record_id")) == "1030"
        and feature["properties"].get("time_start_bp") == 0
    ]
    assert len(selected) == 1
    if mutation == "values":
        selected[0]["reconstruction_values"]["Betula"] += 0.1
        selected[0]["reconstruction_values"]["Pinus"] -= 0.1
    else:
        selected[0]["quality_class"] = "low"
    changed = json.dumps(source).encode()
    read_bytes, read_text = Path.read_bytes, Path.read_text

    def overridden_bytes(path: Path) -> bytes:
        return changed if path == target else read_bytes(path)

    def overridden_text(
        path: Path, encoding: str | None = None, errors: str | None = None
    ) -> str:
        if path == target:
            return changed.decode()
        return read_text(path, encoding=encoding, errors=errors)

    monkeypatch.setattr(Path, "read_bytes", overridden_bytes)
    monkeypatch.setattr(Path, "read_text", overridden_text)
    output = ROOT / "artifacts" / f"study-source-refusal-{uuid4().hex}"
    with pytest.raises(ValueError, match="published source"):
        run(ROOT, output)
    assert not output.exists()
    assert read_bytes(target) == original


def test_missing_published_rows_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import source_correspondence
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells

    monkeypatch.setattr(
        source_correspondence,
        "read_landclim_published_inventory",
        lambda *_args, **_kwargs: SimpleNamespace(records=()),
    )
    with pytest.raises(ValueError, match="published source is missing"):
        source_correspondence.reconcile_published_cells(ROOT, load_cells(ROOT))
