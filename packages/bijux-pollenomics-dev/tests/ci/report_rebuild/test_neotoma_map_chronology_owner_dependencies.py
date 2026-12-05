"""Bind the Neotoma map chronology producer chain to report owners."""

import ast
import json
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
BASE = "packages/bijux-pollenomics/src/bijux_pollenomics/"
PROJECTION = BASE + "reporting/map_document/evidence_projection/neotoma.py"
CHRONOLOGY = (
    BASE + "reporting/map_document/evidence_projection/neotoma_metadata/chronology.py"
)
QUALITY = BASE + "collection/sources/neotoma/chronology/quality.py"


def test_map_chronology_import_chain_is_declared_for_projection_owners() -> None:
    projection = ast.parse((ROOT / PROJECTION).read_text())
    chronology = ast.parse((ROOT / CHRONOLOGY).read_text())
    assert any(
        isinstance(n, ast.ImportFrom)
        and n.module == "neotoma_metadata.chronology"
        and any(a.name == "chronology_quality_tables" for a in n.names)
        for n in ast.walk(projection)
    )
    assert any(
        isinstance(n, ast.ImportFrom)
        and n.module
        == "bijux_pollenomics.collection.sources.neotoma.chronology.quality"
        and any(a.name == "assess_neotoma_chronology_quality" for a in n.names)
        for n in ast.walk(chronology)
    )
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [o for o in inventory["owners"] if PROJECTION in o["producer_paths"]]
    assert owners
    for owner in owners:
        assert {CHRONOLOGY, QUALITY}.issubset(owner["producer_paths"]), owner[
            "owner_id"
        ]


def test_map_chronology_helpers_change_declared_input_identity(tmp_path: Path) -> None:
    inputs = {}
    for name in (CHRONOLOGY, QUALITY):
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
