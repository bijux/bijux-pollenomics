"""Bind the REVEALS workflow's input-capture dependency to its owners."""

import ast
import json
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
SOURCE = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/"
REGIONAL = SOURCE + "regional.py"
CAPTURE = SOURCE + "reveals_input_capture.py"
RECONSTRUCTION = (
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/"
)


def test_regional_owners_declare_direct_input_capture() -> None:
    tree = ast.parse((ROOT / REGIONAL).read_text())
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "bijux_pollenomics_lra.workflows.reveals_input_capture"
        and any(alias.name == "capture_reveals_inputs" for alias in node.names)
        for node in ast.walk(tree)
    )
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner for owner in inventory["owners"] if REGIONAL in owner["producer_paths"]
    ]
    assert owners
    for owner in owners:
        assert CAPTURE in owner["producer_paths"], owner["owner_id"]


def test_input_capture_changes_producer_identity(tmp_path: Path) -> None:
    path = tmp_path / CAPTURE
    path.parent.mkdir(parents=True)
    path.write_text("original\n")
    before = producer_input_identity({CAPTURE: path}, tmp_path)
    path.write_text("changed\n")
    assert (
        producer_input_identity({CAPTURE: path}, tmp_path)[CAPTURE] != before[CAPTURE]
    )


def test_regional_ppe_normalization_has_owned_source() -> None:
    consumer = RECONSTRUCTION + "regional.py"
    helper = RECONSTRUCTION + "regional_inputs.py"
    tree = ast.parse((ROOT / consumer).read_text())
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "bijux_pollenomics_lra.reconstruction.regional_inputs"
        and any(alias.name == "_normalise_ppe_table" for alias in node.names)
        for node in ast.walk(tree)
    )
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner for owner in inventory["owners"] if consumer in owner["producer_paths"]
    ]
    assert owners
    for owner in owners:
        assert helper in owner["producer_paths"], owner["owner_id"]


def test_uncertainty_snapshot_owner_follows_both_consumers() -> None:
    """Both public uncertainty paths bind their shared source owner."""
    model = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/uncertainty_source.py"
    consumers = [
        RECONSTRUCTION + "regional_inputs.py",
        RECONSTRUCTION + "likelihood/shared_ppe_likelihood.py",
    ]
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    for consumer in consumers:
        tree = ast.parse((ROOT / consumer).read_text())
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "bijux_pollenomics_lra.models.uncertainty_source"
            and any(alias.name == "_snapshot_uncertainty" for alias in node.names)
            for node in ast.walk(tree)
        )
        owners = [
            owner
            for owner in inventory["owners"]
            if consumer in owner["producer_paths"]
        ]
        assert owners
        for owner in owners:
            assert model in owner["producer_paths"], owner["owner_id"]
