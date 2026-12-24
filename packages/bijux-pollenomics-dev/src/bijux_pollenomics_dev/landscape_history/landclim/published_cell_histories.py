"""Reconcile published whole-cell histories without imputing unavailable windows."""

from __future__ import annotations

from collections import Counter
import hashlib
import importlib
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    read_landclim_published_inventory,
)

from .classification import classify_means
from .inputs import SOURCE, WINDOWS, load_cells
from .paired_sensitivity import diagnostic
from .source_correspondence import PREDECESSOR_RECEIPT


def histories(repository: Path) -> dict[str, Any]:
    """Return each source grid and window with qualified modeled values.

    The retained source checks are before-and-after byte checks, not an atomic
    snapshot or authentication of all transitive runtime dependencies.
    """
    root = repository.resolve()
    names = (
        "classification",
        "inputs",
        "paired_sensitivity",
        "published_cell_histories",
        "source_correspondence",
    )
    owner_paths: dict[str, Path] = {}
    for name in names:
        module = importlib.import_module(
            f"bijux_pollenomics_dev.landscape_history.landclim.{name}"
        )
        if module.__file__ is None:
            raise ValueError(f"Missing calculation owner: {name}")
        loaded = Path(module.__file__).resolve()
        expected = (
            root
            / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
            / f"{name}.py"
        )
        if (
            expected.is_symlink()
            or not expected.resolve().is_relative_to(root)
            or loaded != expected.resolve()
        ):
            raise ValueError(f"Calculation owner outside requested checkout: {name}")
        owner_paths[name] = loaded
    raw_owner = importlib.import_module(read_landclim_published_inventory.__module__)
    if raw_owner.__file__ is None:
        raise ValueError("Missing published inventory owner")
    raw_expected = (
        root
        / "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/published_inventory/reading.py"
    )
    if (
        raw_expected.is_symlink()
        or not raw_expected.resolve().is_relative_to(root)
        or Path(raw_owner.__file__).resolve() != raw_expected.resolve()
    ):
        raise ValueError("Published inventory owner outside requested checkout")
    owner_paths["published_inventory_reading"] = raw_expected
    owner_hash = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in owner_paths.items()
    }
    authority = diagnostic(root)
    cells = load_cells(root)
    raw = read_landclim_published_inventory(
        root / "data/landclim/raw", predecessor_receipt=root / PREDECESSOR_RECEIPT
    )
    raw_by_key = {(row.cell_id, row.time_window): row for row in raw.records}
    if len(raw_by_key) != len(raw.records):
        raise ValueError("Duplicate raw grid-window source identity")
    grouped: dict[str, list[dict[str, Any]]] = {}
    seen = set()
    for cell in cells:
        key = (cell.grid_id, cell.younger_bp, cell.older_bp)
        if key in seen:
            raise ValueError("Duplicate grid-window identity")
        seen.add(key)
        values = (
            classify_means(cell.estimates)
            if cell.status == "eligible"
            else {"source_OL": None, "source_AL": None}
        )
        if cell.status == "eligible" and (
            values["source_OL"] is None or values["source_AL"] is None
        ):
            raise ValueError("Eligible grid lacks a modeled component")
        native = raw_by_key.get((cell.grid_id, f"{cell.younger_bp}-{cell.older_bp} BP"))
        if native is None:
            raise ValueError("Published source locator unavailable")
        grouped.setdefault(cell.grid_id, []).append(
            {
                "grid_id": cell.grid_id,
                "longitude": cell.longitude,
                "latitude": cell.latitude,
                "younger_bp": cell.younger_bp,
                "older_bp": cell.older_bp,
                "status": cell.status,
                "reason": cell.reason,
                "quality": cell.quality,
                "source_OL": values["source_OL"],
                "source_AL": values["source_AL"],
                "source_Secale": cell.estimates["Secale"]
                if cell.status == "eligible"
                else None,
                "source_Cerealia_t": cell.estimates["Cerealia.t"]
                if cell.status == "eligible"
                else None,
                "unit": "percentage_cover",
                "normalized_source": SOURCE,
                "raw_archive_source": "data/landclim/raw/landclim_ii_reveals_results.zip",
                "mean_source_locator": native.mean_source_locator,
                "standard_error_source_locator": native.standard_error_source_locator,
                "quality_source": "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx",
            }
        )
    if any(
        {(row["younger_bp"], row["older_bp"]) for row in rows} != set(WINDOWS)
        for rows in grouped.values()
    ):
        raise ValueError("Incomplete grid-window roster")
    for rows in grouped.values():
        rows.sort(key=lambda row: (row["younger_bp"], row["older_bp"]))
    recent_changes: dict[str, dict[str, float | None]] = {}
    for grid_id, rows in grouped.items():
        recent = {(row["younger_bp"], row["older_bp"]): row for row in rows}
        younger, older = recent[(0, 100)], recent[(100, 350)]
        recent_changes[grid_id] = {}
        for metric in ("source_OL", "source_AL"):
            yvalue, ovalue = younger[metric], older[metric]
            recent_changes[grid_id][metric] = (
                yvalue - ovalue if yvalue is not None and ovalue is not None else None
            )
    for path, expected_hash in {
        **authority["input_sha256"],
        **authority["published_source_sha256"],
    }.items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != expected_hash:
            raise ValueError(f"Source changed while calculating: {path}")
    if {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in owner_paths.items()
    } != owner_hash:
        raise ValueError("Calculation owner changed during analysis")
    return {
        "source_identity": authority["input_sha256"],
        "published_source_sha256": authority["published_source_sha256"],
        "direct_owner_sha256": owner_hash,
        "counts": dict(
            Counter(row["status"] for rows in grouped.values() for row in rows)
        ),
        "histories": dict(sorted(grouped.items())),
        "recent_change_pp": recent_changes,
    }
