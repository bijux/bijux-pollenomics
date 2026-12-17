"""Artifact destination and frozen-source refusal behavior."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest


def test_workflow_refuses_existing_or_external_destination(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.workflow import run

    existing = tmp_path / "artifacts" / "existing"
    existing.mkdir(parents=True)
    with pytest.raises(ValueError, match="absent"):
        run(tmp_path, existing)
    with pytest.raises(ValueError, match="artifacts"):
        run(tmp_path, tmp_path / "external")
    assert list(existing.iterdir()) == []


def test_workflow_refuses_changed_frozen_baseline_before_output(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs import (
        BASE_CSV,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.workflow import run

    source = tmp_path / BASE_CSV
    source.parent.mkdir(parents=True)
    source.write_text("changed baseline\n")
    output = tmp_path / "artifacts" / "result"
    with pytest.raises(ValueError, match="baseline identity"):
        run(tmp_path, output)
    assert not output.exists()


def test_workflow_refuses_changed_explicit_baseline_before_output(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.workflow import run

    baseline = tmp_path / "artifacts" / "fresh" / "trajectories.csv"
    baseline.parent.mkdir(parents=True)
    baseline.write_text("changed baseline\n")
    output = tmp_path / "artifacts" / "result"
    with pytest.raises(ValueError, match="baseline identity"):
        run(tmp_path, output, baseline=baseline)
    assert not output.exists()


def test_workflow_rechecks_the_selected_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.indicators import workflow
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs import (
        BASE_PATHS,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE_PATHS
    from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
        PREDECESSOR_RECEIPT,
    )

    for name in (*SOURCE_PATHS, PREDECESSOR_RECEIPT, *BASE_PATHS):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("retained")
    selected = tmp_path / "artifacts" / "fresh" / "trajectories.csv"
    selected.parent.mkdir(parents=True)
    selected.write_text("selected")
    monkeypatch.setattr(
        workflow, "BASE_SHA256", hashlib.sha256(b"selected").hexdigest()
    )
    monkeypatch.setattr(workflow, "load_cells", lambda _: ())
    monkeypatch.setattr(workflow, "reconcile_published_cells", lambda *_: ())

    def read_then_change(path: Path) -> list[Any]:
        assert path == selected
        path.write_text("changed")
        return []

    monkeypatch.setattr(workflow, "read_base_rows", read_then_change)
    monkeypatch.setattr(workflow, "derive_rows", lambda *_: [{"metrics": {}}])
    with pytest.raises(ValueError, match="changed during execution"):
        workflow.run(tmp_path, tmp_path / "artifacts" / "result", baseline=selected)


def test_selected_baseline_is_recorded_only_for_explicit_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.indicators import workflow
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs import (
        BASE_CSV,
    )

    canonical = tmp_path / BASE_CSV
    canonical.parent.mkdir(parents=True)
    canonical.write_text("baseline")
    selected = tmp_path / "artifacts" / "fresh.csv"
    selected.parent.mkdir(parents=True)
    selected.write_text("baseline")
    monkeypatch.setattr(
        workflow, "BASE_SHA256", hashlib.sha256(b"baseline").hexdigest()
    )
    monkeypatch.setattr(workflow, "SOURCE_PATHS", ())
    monkeypatch.setattr(workflow, "PREDECESSOR_RECEIPT", "receipt.json")
    (tmp_path / "receipt.json").write_text("receipt")
    monkeypatch.setattr(workflow, "BASE_PATHS", ())
    monkeypatch.setattr(workflow, "_source_pins", list)
    monkeypatch.setattr(workflow, "load_cells", lambda _: ())
    monkeypatch.setattr(workflow, "reconcile_published_cells", lambda *_: ())
    monkeypatch.setattr(workflow, "read_base_rows", lambda _: [])
    monkeypatch.setattr(workflow, "derive_rows", lambda *_: [{"metrics": {}}])
    default_output = tmp_path / "artifacts" / "default"
    selected_output = tmp_path / "artifacts" / "selected"
    workflow.run(tmp_path, default_output)
    workflow.run(tmp_path, selected_output, baseline=selected)
    default_summary = json.loads((default_output / "summary.json").read_text())
    selected_summary = json.loads((selected_output / "summary.json").read_text())
    assert "selected_baseline" not in default_summary
    assert selected_summary["selected_baseline"]["path"] == str(selected)
    assert (
        selected_summary["selected_baseline"]["sha256"]
        == hashlib.sha256(b"baseline").hexdigest()
    )


def test_workflow_rechecks_predecessor_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A changed receipt cannot be returned as a completed calculation."""
    from bijux_pollenomics_dev.landscape_history.landclim.indicators import workflow

    receipt = tmp_path / "receipt.json"
    receipt.write_text("original")
    baseline = tmp_path / "baseline.csv"
    baseline.write_text("baseline")
    monkeypatch.setattr(workflow, "PREDECESSOR_RECEIPT", "receipt.json")
    monkeypatch.setattr(workflow, "SOURCE_PATHS", ())
    monkeypatch.setattr(workflow, "BASE_PATHS", ())
    monkeypatch.setattr(
        workflow, "BASE_SHA256", hashlib.sha256(b"baseline").hexdigest()
    )
    monkeypatch.setattr(workflow, "_source_pins", list)
    monkeypatch.setattr(workflow, "load_cells", lambda _: ())
    monkeypatch.setattr(workflow, "reconcile_published_cells", lambda *_: ())
    monkeypatch.setattr(workflow, "read_base_rows", lambda _: [])

    def change_receipt(*_: object) -> list[dict[str, Any]]:
        receipt.write_text("changed")
        return [{"metrics": {}}]

    monkeypatch.setattr(workflow, "derive_rows", change_receipt)
    output = tmp_path / "artifacts" / "result"
    with pytest.raises(ValueError, match="changed during execution"):
        workflow.run(tmp_path, output, baseline=baseline)
    assert not (output / "summary.json").exists()
