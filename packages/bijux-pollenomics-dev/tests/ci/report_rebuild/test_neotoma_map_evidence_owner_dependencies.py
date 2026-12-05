"""Bind direct Neotoma map evidence and custody helpers to their owners."""

import ast
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
BASE = "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/"
PROJECTION = BASE + "map_document/evidence_projection/neotoma.py"
LAYERS = BASE + "bundles/atlas_bundle/layers.py"
OBSERVATIONS = (
    BASE + "map_document/evidence_projection/neotoma_metadata/observations.py"
)
ISSUES = BASE + "map_document/evidence_projection/neotoma_metadata/source_issues.py"
BINDING = BASE + "map_document/evidence_projection/neotoma_site_binding.py"


@pytest.mark.parametrize(
    "consumer, helper, module, name",
    [
        (
            PROJECTION,
            OBSERVATIONS,
            "neotoma_metadata.observations",
            "observation_table",
        ),
        (PROJECTION, ISSUES, "neotoma_metadata.source_issues", "source_issue_tables"),
        (PROJECTION, BINDING, "neotoma_site_binding", "validate_neotoma_site_binding"),
        (
            LAYERS,
            BINDING,
            "map_document.evidence_projection.neotoma_site_binding",
            "require_neotoma_binding_owner",
        ),
    ],
)
def test_map_consumer_owners_declare_called_helper(
    consumer: str, helper: str, module: str, name: str
) -> None:
    tree = ast.parse((ROOT / consumer).read_text())
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == module
        and any(alias.name == name for alias in node.names)
        for node in ast.walk(tree)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == name
        for node in ast.walk(tree)
    )
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner for owner in inventory["owners"] if consumer in owner["producer_paths"]
    ]
    assert owners
    for owner in owners:
        assert helper in owner["producer_paths"], owner["owner_id"]


def test_each_map_helper_changes_producer_identity(tmp_path: Path) -> None:
    inputs = {}
    for name in (OBSERVATIONS, ISSUES, BINDING):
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
