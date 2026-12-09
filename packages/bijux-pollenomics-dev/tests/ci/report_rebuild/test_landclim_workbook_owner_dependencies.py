"""Bind the LandClim I workbook reader to its report-producing owners."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SOURCE = "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/time_windows/"
IMPORTER = SOURCE + "landclim_i.py"


def test_landclim_producers_declare_workbook_source_dependencies() -> None:
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner for owner in inventory["owners"] if IMPORTER in owner["producer_paths"]
    ]
    assert owners
    for owner in owners:
        for path in (SOURCE + "landclim_i_cells.py", SOURCE + "landclim_i_source.py"):
            assert path in owner["producer_paths"], owner["owner_id"]


def test_marquer_collection_producers_declare_snapshot_dependencies() -> None:
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    owners = [
        owner
        for owner in inventory["owners"]
        if SOURCE + "__init__.py" in owner["producer_paths"]
    ]
    assert owners
    for owner in owners:
        for name in (
            "marquer_inventory.py",
            "marquer_current.py",
            "marquer_candidate.py",
        ):
            assert SOURCE + name in owner["producer_paths"], owner["owner_id"]
