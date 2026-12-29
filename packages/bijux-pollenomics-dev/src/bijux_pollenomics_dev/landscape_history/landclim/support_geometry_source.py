"""Verify the exact published geometry used by the changing-support certificate."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path

from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    read_landclim_published_inventory,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .inputs import SOURCE, CellWindow
from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells


def _check_exact_rectangles(repository: Path, cells: tuple[CellWindow, ...]) -> None:
    source = json.loads(
        read_regular_file(repository / SOURCE, max_bytes=64 * 1024**2),
        parse_float=Decimal,
    )
    remaining = {(c.grid_id, c.younger_bp, c.older_bp): c for c in cells}
    for feature in source["features"]:
        properties = feature["properties"]
        if (
            properties.get("dataset_id") != "937075"
            or properties.get("country") != "Sweden"
        ):
            continue
        key = (
            str(properties["parent_grid_record_id"]),
            properties["time_start_bp"],
            properties["time_end_bp"],
        )
        cell = remaining.pop(key, None)
        shape = feature["geometry"]
        if cell is None or shape["type"] != "Polygon":
            raise ValueError(f"Unknown exact source rectangle: {key}")
        x = Fraction(cell.longitude) - Fraction(1, 2)
        y = Fraction(cell.latitude) - Fraction(1, 2)
        expected = [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]]
        if shape["coordinates"] != expected:
            raise ValueError(f"Exact normalized rectangle differs: {key}")
    if remaining:
        raise ValueError("An exact normalized source rectangle is missing")


def reconcile_published_geometry(
    repository: Path, cells: tuple[CellWindow, ...]
) -> None:
    """Reconcile covered cells and exact source tokens before enclosing area."""
    _check_exact_rectangles(repository, cells)
    reconcile_published_cells(repository, cells)
    inventory = read_landclim_published_inventory(
        repository / "data/landclim/raw",
        predecessor_receipt=repository / PREDECESSOR_RECEIPT,
    )
    centres = {
        (cell.grid_id, f"{cell.younger_bp}-{cell.older_bp} BP"): (
            Fraction(cell.longitude),
            Fraction(cell.latitude),
        )
        for cell in cells
    }
    for row in inventory.records:
        key = (row.cell_id, row.time_window)
        expected = centres.pop(key, None)
        if (
            expected is not None
            and (
                Fraction(row.mean_longitude_token),
                Fraction(row.mean_latitude_token),
            )
            != expected
        ):
            raise ValueError(f"Exact published grid centre differs: {key}")
    if centres:
        raise ValueError("An exact published grid centre is missing")
