"""Keep the shared Neotoma specimen vocabulary in dependent report custody."""

import json
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild.evidence import producer_input_identity

ROOT = Path(__file__).resolve().parents[5]
NATIVE_ELEMENTS = "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/native_elements.py"
DIRECT_IMPORTERS = {
    "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/variables.py",
    "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/materialization/neotoma/series/__init__.py",
    "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/classification/neotoma/concepts.py",
}


def test_native_element_importers_declare_vocabulary_owner() -> None:
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner
        for owner in inventory["owners"]
        if DIRECT_IMPORTERS.intersection(owner["producer_paths"])
    ]
    assert owners
    for owner in owners:
        assert NATIVE_ELEMENTS in owner["producer_paths"], owner["owner_id"]


def test_native_element_changes_update_input_identity(tmp_path: Path) -> None:
    source = tmp_path / NATIVE_ELEMENTS
    source.parent.mkdir(parents=True)
    source.write_text("original\n")
    before = producer_input_identity({NATIVE_ELEMENTS: source}, tmp_path)
    source.write_text("changed\n")
    assert producer_input_identity({NATIVE_ELEMENTS: source}, tmp_path) != before
