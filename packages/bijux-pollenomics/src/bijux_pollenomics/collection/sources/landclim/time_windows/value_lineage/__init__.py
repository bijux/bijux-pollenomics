"""Inspect source-owned LandClim I value locators without writing products.

Hashes identify the checked workbooks, parser owners, and numeric validator. They do not bind
loaded code, other dependencies, or concurrent changes between file reads.
The existing Nordic boundary classifier is used for selection; its assignment
is not an authoritative statement about a source cell's country.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, cast

from bijux_pollenomics.collection.intake.workbooks import (
    read_xlsx_sheet_rows_bytes as _read_xlsx_sheet_rows_bytes,
)
from bijux_pollenomics.collection.sources.boundaries.store import (
    load_repository_country_boundaries,
)
from bijux_pollenomics.config import NORDIC_BBOX

from .. import landclim_i, landclim_i_cells, landclim_i_source

WORKBOOK_PINS = {
    "landclim_i_land_cover_types.xlsx": "851774cece8fb87928028a0da0e9ab7314ac083fdcca2d1565c00a7aa24d7081",
    "landclim_i_plant_functional_types.xlsx": "49146055ab0244bb77967304f39161392dbec0b70e7f8ec6f35776b73b4daee8",
}
_OWNER_PINS = {
    "landclim_i_source.py": "eb748b6bb2a310b0480e494fb23470d5e68b08f7d5cb6b6bf9745f24d036f2bf",
    "landclim_i.py": "fe9f5e9bd6f9d7c3e606ab030d331ad07282be1b2ff3b7edb2f29a5c65bb6d51",
    "landclim_i_cells.py": "04086c8ece92cb83ecc80d254842c7571fb247ef710e7ac22e6bbaabfe52289e",
}


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_cell(
    repository: Path,
    *,
    physical_cell: str,
    source_grid_id: str,
    window: str,
    source_literals: bool = False,
) -> dict[str, Any]:
    """Return paired source locators for one exact Nordic-selected cell/window."""
    if any(
        not value or value != value.strip()
        for value in (physical_cell, source_grid_id, window)
    ):
        raise ValueError("LandClim I selector identity is empty or unnormalized")
    raw = repository / "data/landclim/raw"
    for name, expected in WORKBOOK_PINS.items():
        if _digest(raw / name) != expected:
            raise ValueError(f"LandClim I workbook identity differs: {name}")
    for module in (landclim_i, landclim_i_cells, landclim_i_source):
        if module.__file__ is None:
            raise ValueError("LandClim I owner file is unavailable")
        path = Path(module.__file__)
        if _digest(path) != _OWNER_PINS.get(path.name):
            raise ValueError(f"LandClim I owner identity differs: {path.name}")
    boundaries = load_repository_country_boundaries(repository / "data")
    features: dict[tuple[str, str, str], dict[str, object]] = {}
    lineage: list[dict[str, object]] = []
    for name, group in (
        ("landclim_i_land_cover_types.xlsx", "land_cover_types"),
        ("landclim_i_plant_functional_types.xlsx", "plant_functional_types"),
    ):
        landclim_i._merge_landclim_i_time_windows(
            features,
            raw / name,
            value_group=group,
            bbox=NORDIC_BBOX,
            country_boundaries=boundaries,
            lineage=lineage,
        )
    feature = features.get(("897303", physical_cell, window))
    records = [
        row
        for row in lineage
        if row["physical_cell"] == physical_cell and row["window"] == window
    ]
    if (
        feature is None
        or len(records) != 2
        or {row["group"] for row in records}
        != {"land_cover_types", "plant_functional_types"}
        or any(row["source_grid_id"] != source_grid_id for row in records)
    ):
        raise ValueError(
            "LandClim I selected physical, window, group or source identity differs"
        )
    props = cast(dict[str, Any], feature["properties"])
    result: dict[str, Any] = {
        "schema": "landclim-i-value-lineage-v1",
        "dataset_doi": "https://doi.org/10.1594/PANGAEA.897303",
        "dataset_attribution": (
            "Gaillard, M.-J. (2019). First pollen-based REVEALS reconstruction of "
            "vegetation abundance in Europe for five time windows between 6k years BP "
            "and present. PANGAEA."
        ),
        "dataset_license": "CC BY 4.0",
        "underlying_input_rights": "not established by the published dataset license",
        "physical_cell": physical_cell,
        "source_grid_id": source_grid_id,
        "window": window,
        "unit": "proportion_of_grid_cell",
        "locator_convention": "Worksheet row and column numbers are 1-based.",
        "components": records,
        "values": props["reconstruction_values"],
        "standard_errors": props["standard_errors"],
        "workbook_sha256": dict(WORKBOOK_PINS),
        "owner_sha256": dict(_OWNER_PINS),
        "scope": "Nordic selection under existing boundary classifier; no authoritative country assignment, source authentication or atomic read is claimed.",
    }
    if source_literals:
        literals: dict[str, dict[str, dict[str, str]]] = {}
        for component in records:
            group = cast(str, component["group"])
            workbook = raw / cast(str, component["workbook"])
            payload = workbook.read_bytes()
            if hashlib.sha256(payload).hexdigest() != WORKBOOK_PINS[workbook.name]:
                raise ValueError(
                    "LandClim I workbook identity changed before literal read"
                )
            group_literals: dict[str, dict[str, str]] = {}
            for kind, field, columns in (
                ("mean", "values", "mean_columns"),
                ("standard_error", "standard_errors", "standard_error_columns"),
            ):
                locator = cast(dict[str, Any], component[kind])
                rows = _read_xlsx_sheet_rows_bytes(payload, locator["sheet"])
                native = rows[locator["row"] - 1]
                tokens: dict[str, str] = {}
                for label, column in cast(dict[str, int], component[columns]).items():
                    token = native[column - 1]
                    if not token or float(token) != result[field][group][label]:
                        raise ValueError(
                            "LandClim I native literal differs from selected value"
                        )
                    tokens[label] = token
                group_literals[kind] = tokens
            literals[group] = group_literals
        if any(
            _digest(raw / name) != expected for name, expected in WORKBOOK_PINS.items()
        ):
            raise ValueError("LandClim I workbook identity changed during literal read")
        result["source_literals"] = literals
    return result


def main() -> None:
    """Print a single source-bound locator result as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--physical-cell", required=True)
    parser.add_argument("--source-grid-id", required=True)
    parser.add_argument("--window", required=True)
    parser.add_argument("--source-literals", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            inspect_cell(
                args.repository,
                physical_cell=args.physical_cell,
                source_grid_id=args.source_grid_id,
                window=args.window,
                source_literals=args.source_literals,
            ),
            indent=2,
        )
    )
