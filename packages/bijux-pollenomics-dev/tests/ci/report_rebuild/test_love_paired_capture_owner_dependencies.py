"""Bind direct LOVE and paired capture dependencies to prospective owners."""

import ast
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
SOURCE = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/"
LOVE = SOURCE + "love_input_capture.py"
PAIRED = SOURCE + "paired_input_capture.py"
REVEALS = SOURCE + "reveals_input_capture.py"
PREPARATION = SOURCE + "love_preparation.py"


@pytest.mark.parametrize(
    "consumer,helper,module,name",
    [
        (SOURCE + "local.py", LOVE, "love_input_capture", "capture_love_inputs"),
        (SOURCE + "local.py", PREPARATION, "love_preparation", "_prepare_love_params"),
        (
            SOURCE + "local.py",
            PREPARATION,
            "love_preparation",
            "love_compatibility_mode",
        ),
        (SOURCE + "paired.py", PAIRED, "paired_input_capture", "capture_paired_inputs"),
        (SOURCE + "series.py", PAIRED, "paired_input_capture", "capture_paired_inputs"),
        (LOVE, REVEALS, "reveals_input_capture", "reject_capture_metadata"),
        (PAIRED, REVEALS, "reveals_input_capture", "reject_capture_metadata"),
    ],
)
def test_direct_snapshot_consumer_owners_declare_helper(
    consumer: str, helper: str, module: str, name: str
) -> None:
    tree = ast.parse((ROOT / consumer).read_text())
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "bijux_pollenomics_lra.workflows." + module
        and any(alias.name == name for alias in node.names)
        for node in ast.walk(tree)
    )
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner for owner in inventory["owners"] if consumer in owner["producer_paths"]
    ]
    assert owners
    for owner in owners:
        assert helper in owner["producer_paths"], owner["owner_id"]


def test_snapshot_helpers_each_affect_producer_identity(tmp_path: Path) -> None:
    inputs = {}
    for name in (LOVE, PAIRED, PREPARATION):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("original\n")
        inputs[name] = path
    before = producer_input_identity(inputs, tmp_path)
    for name, path in inputs.items():
        path.write_text("changed\n")
        after = producer_input_identity(inputs, tmp_path)
        assert after[name] != before[name]
        assert all(after[other] == before[other] for other in inputs if other != name)
        path.write_text("original\n")
