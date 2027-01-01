"""Build Marquer source windows without placing unresolved support on a map."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
from pathlib import Path
from typing import Any

from ....intake.workbooks import CapturedWorkbook
from .marquer_inventory import inventory_marquer_workbook

_WORKBOOK_BYTES = 401595
_WORKBOOK_SHA256 = "d3076ebfc87a9a8f4bfa08698e49e95bf7c307a89990d1825f1d1ccddf719a05"

# Taxon-axis labels in the pinned 900966 workbook's REVEALS 36GCs sheet.
MARQUER_COVER_TAXA = (
    "Abies",
    "Alnus",
    "Artemisia",
    "Betula",
    "Calluna vulgaris",
    "Carpinus",
    "Cerealia-t",
    "Corylus",
    "Cyperaceae",
    "Fagus",
    "Filipendula",
    "Fraxinus",
    "Gramineae",
    "Juniperus",
    "Picea",
    "Pinus",
    "Plantago lanceolata",
    "Plantago media",
    "Plantago montana",
    "Quercus",
    "Rumex acetosa-t",
    "Salix",
    "Secale-t",
    "Tilia",
    "Ulmus",
)


def capture_known_marquer(path: Path) -> CapturedWorkbook | None:
    """Capture the pinned Marquer workbook; leave other inputs to the legacy parser."""
    if not path.is_file():
        return None
    with path.open("rb") as stream:
        payload = stream.read(_WORKBOOK_BYTES + 1)
    if (
        len(payload) != _WORKBOOK_BYTES
        or hashlib.sha256(payload).hexdigest() != _WORKBOOK_SHA256
    ):
        if path.name == "marquer_2017_reveals_taxa_grid_cells.xlsx":
            raise ValueError(
                "Marquer retained workbook does not match its pinned source"
            )
        return None
    return CapturedWorkbook(path.name, payload)


def merge_captured_marquer(
    features: dict[tuple[str, str, str], dict[str, object]],
    workbook: CapturedWorkbook,
    *,
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
) -> list[dict[str, Any]]:
    """Retain supported map features and explicit unlocated source windows."""
    from . import (
        _polygon_center,
        _properties,
        _temporal_grid_feature,
        classify_country,
        normalize_landclim_time_window_label,
        point_in_bbox,
    )

    inventory = inventory_marquer_workbook(workbook)
    grids = {grid["cell_id"]: grid for grid in inventory["grids"]}
    windows = {
        window["code"]: normalize_landclim_time_window_label(
            window["source_label"] + " BP"
        )
        for window in inventory["windows"]
    }
    pending: dict[tuple[str, str, str], dict[str, object]] = {}
    nonspatial: list[dict[str, Any]] = []
    for row in inventory["records"]:
        cell = row["cell_id"]
        grid = grids[cell]
        time_window = windows[row["window_code"]]
        if grid["inferred_geometry"] is None:
            nonspatial.append(
                {
                    "dataset_id": "900966",
                    "record_id": row["record_id"],
                    "cell_id": "GC" + cell,
                    "time_window": time_window,
                    "geometry": None,
                    "spatial_status": "unlocated_not_bbox_admitted",
                    "geometry_reason": grid["reason"],
                    "means": row["means"],
                    "standard_errors": row["standard_errors"],
                    "mean_locator": row["mean_locator"],
                    "error_locator": row["error_locator"],
                    "source_sha256": inventory["workbook_sha256"],
                    "source_doi": inventory["dataset_doi"],
                    "attribution": inventory["attribution"],
                    "license": inventory["license"],
                    "value_unit": inventory["value_unit"],
                    "pollen_input_rights": "not_established",
                    "bbox_filter_applied": False,
                }
            )
            continue
        geometry = grid["inferred_geometry"]
        longitude, latitude = _polygon_center(geometry)
        if not point_in_bbox(longitude, latitude, bbox):
            continue
        country = classify_country(longitude, latitude, country_boundaries)
        if not country or not row["means"]:
            continue
        cell_id = "GC" + cell
        key = ("900966", cell_id, time_window)
        if key in pending:
            raise ValueError("Marquer repeats selected grid and time window")
        feature = _temporal_grid_feature(
            dataset_id="900966",
            cell_id=cell_id,
            cell_label="Marquer " + cell_id,
            time_window=time_window,
            country=country,
            geometry=geometry,
            provenance_path=f"data/landclim/raw/{workbook.name}",
            provenance_locator="REVEALS 36GCs:" + row["record_id"],
            value_unit="proportion_of_plant_cover",
        )
        properties = _properties(feature)
        properties["reconstruction_values"] = row["means"]
        properties["standard_errors"] = row["standard_errors"]
        properties["geometry_support"] = {
            "status": grid["geometry_status"],
            "authoritative": False,
        }
        pending[key] = feature
    features.update(pending)
    return nonspatial
