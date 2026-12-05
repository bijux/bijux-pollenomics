"""Bind the Neotoma decoders' direct helpers to prospective report owners."""

import json
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
SOURCE = "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/"
DECODERS = {SOURCE + "client.py", SOURCE + "production/validation.py"}
HELPERS = {
    SOURCE + "count_precision.py",
    SOURCE + "chronology_precision.py",
    SOURCE + "sample_precision.py",
    SOURCE + "site_unit_precision.py",
    SOURCE + "taxon_precision.py",
}


def test_report_owners_declare_decoder_helpers() -> None:
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner
        for owner in inventory["owners"]
        if DECODERS.intersection(owner["producer_paths"])
    ]
    assert owners
    for owner in owners:
        assert HELPERS.issubset(owner["producer_paths"]), owner["owner_id"]


def test_each_decoder_helper_changes_producer_input_identity(tmp_path: Path) -> None:
    inputs = {}
    for name in sorted(HELPERS):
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
