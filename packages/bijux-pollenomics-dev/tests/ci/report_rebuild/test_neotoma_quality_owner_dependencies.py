"""Bind the direct chronology-quality dependency to prospective owners."""

import json
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
ACCOUNTING = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/materialization/neotoma/accounting.py"
QUALITY = "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/chronology/quality.py"


def test_neotoma_accounting_owners_declare_chronology_quality() -> None:
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [o for o in inventory["owners"] if ACCOUNTING in o["producer_paths"]]
    assert owners
    for owner in owners:
        assert QUALITY in owner["producer_paths"], owner["owner_id"]


def test_chronology_quality_changes_declared_input_identity(tmp_path: Path) -> None:
    source = tmp_path / QUALITY
    source.parent.mkdir(parents=True)
    source.write_text("original\n")
    before = producer_input_identity({QUALITY: source}, tmp_path)
    source.write_text("changed\n")
    assert (
        producer_input_identity({QUALITY: source}, tmp_path)[QUALITY] != before[QUALITY]
    )
