"""Reconcile Swedish study inputs with the published mean, SE and quality."""

from __future__ import annotations

from pathlib import Path

from bijux_pollenomics import config
from bijux_pollenomics.collection import spatial
from bijux_pollenomics.collection.sources.boundaries import (
    collection as boundary_collection,
)
from bijux_pollenomics.collection.sources.boundaries import store as boundary_store
from bijux_pollenomics.collection.sources.boundaries.store import (
    load_repository_country_boundaries,
)
from bijux_pollenomics.collection.sources.landclim import quality
from bijux_pollenomics.collection.sources.landclim.collection.receipt import (
    predecessor,
    validation,
)
from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    contracts as inventory_contracts,
)
from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    read_landclim_published_inventory,
    source_rows,
)
from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    reading as inventory_reading,
)
from bijux_pollenomics.collection.sources.landclim.quality import (
    _required_landclim_ii_quality_class,
    landclim_ii_quality_lookup,
)
from bijux_pollenomics.collection.spatial import bboxes
from bijux_pollenomics.collection.spatial import (
    country_classification as country_classifier,
)
from bijux_pollenomics.collection.spatial.country_classification import (
    boundary_distance,
    containment,
    decision,
    partitions,
    proximity,
    topology,
)
from bijux_pollenomics.collection.spatial.country_classification import (
    validation as country_validation,
)
from bijux_pollenomics.core import filesystem, text
from bijux_pollenomics.core.filesystem import anchors, regular_inputs

from .inputs import CellWindow
from .source_cohort import SourceCohortDisposition, derive_source_cohort

SOURCE_MODULES = (
    config,
    spatial,
    filesystem,
    text,
    anchors,
    regular_inputs,
    boundary_collection,
    boundary_store,
    bboxes,
    country_classifier,
    boundary_distance,
    containment,
    decision,
    partitions,
    proximity,
    topology,
    country_validation,
    inventory_contracts,
    inventory_reading,
    source_rows,
    quality,
    predecessor,
    validation,
)
PREDECESSOR_RECEIPT = "data/landclim/provenance/landclim-raw-predecessor.json"


def reconcile_published_cells(
    repository: Path, cells: tuple[CellWindow, ...]
) -> tuple[SourceCohortDisposition, ...]:
    """Refuse study rows that differ from their exact published parent records."""
    raw = repository / "data/landclim/raw"
    predecessor = repository / PREDECESSOR_RECEIPT
    inventory = read_landclim_published_inventory(raw, predecessor_receipt=predecessor)
    if not inventory.records:
        raise ValueError("published source is missing study cells")
    quality = landclim_ii_quality_lookup(raw / "landclim_ii_grid_cell_quality.xlsx")
    expected = {
        (cell.grid_id, f"{cell.younger_bp}-{cell.older_bp} BP"): cell for cell in cells
    }
    if len(expected) != len(cells):
        raise ValueError("duplicate study cell while checking published source")
    boundaries = load_repository_country_boundaries(repository / "data")
    dispositions = derive_source_cohort(inventory.records, boundaries)
    source_selected = {
        (item.grid_id, item.window)
        for item in dispositions
        if item.disposition == "selected"
    }
    if source_selected != set(expected):
        raise ValueError("published source cohort membership differs")
    seen: set[tuple[str, str]] = set()
    for row in inventory.records:
        key = (row.cell_id, row.time_window)
        cell = expected.get(key)
        if cell is None:
            continue
        if key in seen:
            raise ValueError(f"duplicate published source cell: {key}")
        seen.add(key)
        source_quality = _required_landclim_ii_quality_class(
            quality,
            grid_id=row.cell_id,
            time_window=row.time_window,
            longitude_token=row.mean_longitude_token,
            latitude_token=row.mean_latitude_token,
        )
        if (
            source_quality != cell.quality
            or row.longitude is None
            or row.latitude is None
            or float(row.longitude) != cell.longitude
            or float(row.latitude) != cell.latitude
        ):
            raise ValueError(f"published source location or quality differs: {key}")
        for estimate in row.estimates:
            if cell.estimates[estimate.variable] != float(
                estimate.mean
            ) or cell.standard_errors[estimate.variable] != float(
                estimate.standard_error
            ):
                raise ValueError(
                    f"published source values differ: {key} {estimate.variable}"
                )
    if seen != set(expected):
        raise ValueError("published source is missing study cells")
    return dispositions
