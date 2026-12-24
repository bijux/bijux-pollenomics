"""Bind component changes to the maintained represented-cell comparison."""

from __future__ import annotations

from collections import defaultdict
import hashlib
from pathlib import Path
import sys
from typing import Any

from . import component_change
from .aggregation import band_index
from .component_change import CellCover, summarize
from .inputs import load_cells
from .represented_comparison import represented_comparison


def source_components(repository: Path) -> dict[str, Any]:
    """Reconcile the maintained source and calculate keyed paired cohorts.

    Weights are represented whole-cell areas, not Swedish land intersections.
    The returned summaries do not establish ecological conversion or cause.
    """
    root = repository.resolve()
    source_dir = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
    )
    owners = (sys.modules[__name__], component_change)
    owner_paths = {}
    for owner in owners:
        if owner.__file__ is None:
            raise ValueError("Component calculation owner has no source identity")
        actual = Path(owner.__file__).resolve()
        expected = source_dir / f"{owner.__name__.rsplit('.', 1)[-1]}.py"
        if expected.is_symlink() or actual != expected.resolve():
            raise ValueError(
                "Component calculation owner differs from requested checkout"
            )
        owner_paths[str(expected.relative_to(root))] = hashlib.sha256(
            actual.read_bytes()
        ).hexdigest()
    comparison = represented_comparison(root)
    cells = load_cells(root)
    lookup = {(c.grid_id, c.younger_bp, c.older_bp): c for c in cells}
    if len(lookup) != len(cells):
        raise ValueError("Duplicate source grid/window")
    rows = []
    omissions = []
    individual_cells = []
    for name, cohort in comparison["cohorts"].items():
        bands: dict[int, list[CellCover]] = defaultdict(list)
        for member in cohort["members"]:
            grid = member["grid_id"]
            older = lookup[grid, 100, 350]
            younger = lookup[grid, 0, 100]
            band = band_index(younger.latitude, 5)
            if (
                band is None
                or older.status != "eligible"
                or younger.status != "eligible"
            ):
                raise ValueError("Represented cohort has unsupported cell")
            bands[band].append(
                CellCover(
                    grid, member["weight_km2"], older.estimates, younger.estimates
                )
            )
        for band in range(5):
            included = bands[band]
            rows.append(
                {
                    "cohort": name,
                    "south_latitude": 55 + 3 * band,
                    "north_latitude": 58 + 3 * band,
                    **summarize(included),
                }
            )
            if name == "fixed_recent":
                for cell in included:
                    individual_cells.append(
                        {
                            "cohort": name,
                            "south_latitude": 55 + 3 * band,
                            "north_latitude": 58 + 3 * band,
                            **summarize([cell]),
                        }
                    )
            if name == "fixed_recent" and band == 0:
                for cell in included:
                    omissions.append(
                        {
                            "omitted_grid_id": cell.grid_id,
                            **summarize(
                                [
                                    other
                                    for other in included
                                    if other.grid_id != cell.grid_id
                                ]
                            ),
                        }
                    )
    for path, expected in {
        **comparison["source_identity"],
        **comparison["published_source_sha256"],
        **owner_paths,
    }.items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source changed during component calculation: {path}")
    for name, expected in comparison["direct_owner_sha256"].items():
        if (
            hashlib.sha256((source_dir / f"{name}.py").read_bytes()).hexdigest()
            != expected
        ):
            raise ValueError(
                f"Represented-cohort owner changed during calculation: {name}"
            )
    return {
        "source_identity": comparison["source_identity"],
        "published_source_sha256": comparison["published_source_sha256"],
        "calculation_sha256": owner_paths,
        "represented_owner_sha256": comparison["direct_owner_sha256"],
        "windows_bp": {"older": [100, 350], "younger": [0, 100]},
        "weight": "represented full spherical grid-cell area; not Swedish land intersection",
        "rows": rows,
        "individual_cells": individual_cells,
        "southern_fixed_recent_leave_one_out": omissions,
    }
