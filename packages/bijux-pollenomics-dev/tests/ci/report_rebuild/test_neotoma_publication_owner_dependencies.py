"""Bind Neotoma provider-publication capture handling to map owners."""

import ast
import json
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
SOURCE = "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_document/evidence_projection/"
SERVICE = SOURCE + "service.py"
PUBLICATIONS = SOURCE + "neotoma_metadata/publications.py"


def test_map_service_owners_declare_publication_capture_helper() -> None:
    tree = ast.parse((ROOT / SERVICE).read_text())
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "neotoma_metadata.publications"
        and any(alias.name == "attach_publication_capture" for alias in node.names)
        for node in ast.walk(tree)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "attach_publication_capture"
        for node in ast.walk(tree)
    )
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner for owner in inventory["owners"] if SERVICE in owner["producer_paths"]
    ]
    assert owners
    for owner in owners:
        assert PUBLICATIONS in owner["producer_paths"], owner["owner_id"]


def test_publication_helper_changes_producer_identity(tmp_path: Path) -> None:
    path = tmp_path / PUBLICATIONS
    path.parent.mkdir(parents=True)
    path.write_text("original\n")
    before = producer_input_identity({PUBLICATIONS: path}, tmp_path)
    path.write_text("changed\n")
    assert (
        producer_input_identity({PUBLICATIONS: path}, tmp_path)[PUBLICATIONS]
        != before[PUBLICATIONS]
    )
