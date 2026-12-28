"""Prepare the complete, source-keyed finite support population."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ...landscape_history.landclim.inputs import SOURCE_PATHS, CellWindow, load_cells
from ...landscape_history.landclim.source_correspondence import (
    reconcile_published_cells,
)
from ..rootsi_landclim_overlap import (
    DOI,
    EXPECTED_CANDIDATE_SHA256,
    PREDECESSOR_RECEIPT,
    RAW_METADATA,
    ROOTSI,
    SITES,
    read_reconciled_metadata,
)

SCHEMA = "rootsi-landclim-conditional-support.v1"
_INPUTS = (
    *map(Path, SOURCE_PATHS),
    PREDECESSOR_RECEIPT,
    SITES,
    *(ROOTSI / name for name in EXPECTED_CANDIDATE_SHA256),
    RAW_METADATA,
)


def _input_pins(repository: Path) -> dict[str, str]:
    return {
        name.as_posix(): sha256(
            read_regular_file(repository / name, max_bytes=64 * 1024**2)
        ).hexdigest()
        for name in _INPUTS
    }


def build(repository: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Use the full Nordic sequence frame for Swedish modeled grid outcomes."""
    before = _input_pins(repository)
    metadata = read_reconciled_metadata(repository)
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)

    held_by_owner = {
        str(row["site_record_id"]): str(row["site_grid_id"]) for row in metadata.rows
    }
    if len(held_by_owner) != 79:
        raise ValueError("Rootsi candidate owner identities differ")
    owners: dict[str, tuple[str, str]] = {}
    for site in metadata.sites:
        key = site["record_id"]
        if key in owners:
            raise ValueError("LandClim sequence identity is duplicated")
        grid = str(dict(json.loads(site["popup_rows_json"]))["LCGRID_ID"])
        owners[key] = (grid, site["country"])
    if len(owners) != 223 or any(
        owners.get(key, (None, None))[0] != grid for key, grid in held_by_owner.items()
    ):
        raise ValueError(
            "Rootsi candidate grid differs from the complete sequence roster"
        )

    cells_by_grid: dict[str, list[CellWindow]] = {}
    for cell in cells:
        cells_by_grid.setdefault(cell.grid_id, []).append(cell)
    sites_by_grid: dict[str, list[tuple[str, str]]] = {
        grid: [] for grid in cells_by_grid
    }
    for key, (grid, country) in owners.items():
        if grid in sites_by_grid:
            sites_by_grid[grid].append((key, country))

    grids: list[dict[str, Any]] = []
    proof_grids: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    for grid in sorted(cells_by_grid, key=int):
        if (
            not grid.isascii()
            or not grid.isdecimal()
            or str(int(grid)) != grid
            or int(grid) <= 0
        ):
            raise ValueError(
                "Modeled grid identity is not a positive canonical decimal"
            )
        members = sorted(sites_by_grid[grid])
        if not members:
            raise ValueError("A modeled grid lacks a nonempty native sequence roster")
        held = [key for key, _ in members if key in held_by_owner]
        alternate = next((key for key, _ in members if key not in held_by_owner), None)
        forced = alternate is None
        witness = members[0][0] if alternate is None else alternate
        outcomes = []
        eligible_windows = []
        for cell in sorted(
            cells_by_grid[grid], key=lambda cell: (cell.younger_bp, cell.older_bp)
        ):
            outcome = {
                "younger_bp": cell.younger_bp,
                "older_bp": cell.older_bp,
                "source_quality": cell.quality,
                "status": cell.status,
                "reason": cell.reason,
            }
            outcomes.append(outcome)
            counts[cell.status] += 1
            if cell.status == "eligible":
                eligible_windows.append(
                    {"youngerBp": cell.younger_bp, "olderBp": cell.older_bp}
                )
        counts["grids_with_candidates"] += bool(held)
        counts["forced_grids"] += forced
        counts["forced_eligible_windows"] += len(eligible_windows) if forced else 0
        grids.append(
            {
                "grid_id": grid,
                "listed_sequences": [
                    {
                        "sequence_id": key,
                        "source_country": country,
                        "held_metadata_candidate": key in held_by_owner,
                    }
                    for key, country in members
                ],
                "forced_under_declared_assumption": forced,
                "unheld_singleton_countermodel": alternate,
                "windows": outcomes,
            }
        )
        proof_grids.append(
            {
                "gridId": int(grid),
                "sites": [key for key, _ in members],
                "windows": eligible_windows,
                "forced": forced,
                "witness": witness,
            }
        )
    if _input_pins(repository) != before:
        raise ValueError("Rootsi support source bytes changed during reconciliation")
    account = {
        "schema_version": SCHEMA,
        "source": DOI,
        "scope": "Metadata-only counterfactual on Swedish-centred modeled grids and the complete Nordic LandClim II sequence roster.",
        "assumptions": [
            "Each eligible modeled window used a nonempty subset of the sequences listed for its own grid.",
            "Every Rootsi metadata candidate is held out. Sequence reuse across windows is unconstrained.",
        ],
        "limits": [
            "Actual contributor windows, historical file reuse, sequence rights, and independence remain unresolved.",
            "A surviving singleton demonstrates logical possibility under the stated assumptions; it does not establish independence.",
            "The modeled result is not independent vegetation ground truth for a held candidate.",
        ],
        "source_sha256": before,
        "denominators": {
            "nordic_sequence_count": len(owners),
            "held_metadata_candidates": len(held_by_owner),
            "swedish_model_grids": len(grids),
            "modeled_windows": len(cells),
            "eligible_windows": counts["eligible"],
            "no_pollen_data_windows": counts["no_data"],
            "invalid_windows": counts["invalid"],
            "grids_with_candidates": counts["grids_with_candidates"],
            "forced_grids": counts["forced_grids"],
            "forced_eligible_windows": counts["forced_eligible_windows"],
            "eligible_windows_with_surviving_singleton": counts["eligible"]
            - counts["forced_eligible_windows"],
        },
        "grids": grids,
    }
    request = {
        "held": sorted(held_by_owner),
        "grids": proof_grids,
        "forcedGrids": counts["forced_grids"],
        "eligibleWindows": counts["eligible"],
        "forcedWindows": counts["forced_eligible_windows"],
    }
    return account, request
