"""Compare LandClim I and II native open-category labels on shared cells."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from statistics import median
from typing import Any, cast

from bijux_pollenomics.collection.sources.boundaries.store import (
    load_repository_country_boundaries,
)
from bijux_pollenomics.collection.sources.landclim.time_windows import (
    landclim_i,
    landclim_i_cells,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.value_lineage import (
    WORKBOOK_PINS,
)
from bijux_pollenomics.config import NORDIC_BBOX

from .inputs import SOURCE, SOURCE_PATHS, load_cells
from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells

WINDOWS = ("0-100 BP", "100-350 BP", "350-700 BP", "2700-3200 BP", "5700-6200 BP")


def join(
    first: dict[tuple[str, str], dict[str, Any]],
    second: dict[tuple[str, str], dict[str, Any]],
) -> list[dict[str, Any]]:
    """Join literal windows and physical cells while preserving missing members."""
    rows = []
    for key in sorted(first.keys() | second.keys()):
        a, b = first.get(key), second.get(key)
        for value, unit in ((a, "proportion_of_grid_cell"), (b, "percentage_cover")):
            if value is None:
                continue
            if value["unit"] != unit:
                raise ValueError("LandClim source unit differs")
            if value["status"] != "eligible":
                continue
            for field in ("mean", "se"):
                number = value[field]
                if (
                    isinstance(number, bool)
                    or not isinstance(number, (int, float))
                    or not math.isfinite(number)
                    or number < 0
                ):
                    raise ValueError("LandClim source value is invalid")
            if value["mean"] > (1 if unit == "proportion_of_grid_cell" else 100):
                raise ValueError("LandClim source mean exceeds its unit")
        status = (
            "missing_landclim_i"
            if a is None
            else "missing_landclim_ii"
            if b is None
            else "landclim_ii_" + b["status"]
            if b["status"] != "eligible"
            else "paired"
        )
        rows.append(
            {
                "physical_cell": key[0],
                "window": key[1],
                "status": status,
                "landclim_i": a,
                "landclim_ii": b,
                "difference_pp": b["mean"] - 100 * a["mean"]
                if status == "paired" and a is not None and b is not None
                else None,
            }
        )
    return rows


def inspect(repository: Path) -> dict[str, Any]:
    """Rebuild source owners, check native values, then compare their selected rows."""
    repository = repository.resolve()
    raw = repository / "data/landclim/raw"
    paths = (
        set(SOURCE_PATHS)
        | {PREDECESSOR_RECEIPT}
        | {f"data/landclim/raw/{name}" for name in WORKBOOK_PINS}
    )

    def hashes() -> dict[str, str]:
        return {
            p: hashlib.sha256((repository / p).read_bytes()).hexdigest()
            for p in sorted(paths)
        }

    before = hashes()
    if any(
        before[f"data/landclim/raw/{name}"] != digest
        for name, digest in WORKBOOK_PINS.items()
    ):
        raise ValueError("LandClim I workbook identity differs")
    boundaries = load_repository_country_boundaries(repository / "data")
    native: dict[tuple[str, str, str], dict[str, object]] = {}
    lineage: list[dict[str, object]] = []
    for filename, group in (
        ("landclim_i_land_cover_types.xlsx", "land_cover_types"),
        ("landclim_i_plant_functional_types.xlsx", "plant_functional_types"),
    ):
        landclim_i._merge_landclim_i_time_windows(
            native,
            raw / filename,
            value_group=group,
            bbox=NORDIC_BBOX,
            country_boundaries=boundaries,
            lineage=lineage,
        )
    locators = {
        (str(r["physical_cell"]), str(r["window"])): r
        for r in lineage
        if r["group"] == "land_cover_types"
    }
    if len(locators) != sum(r["group"] == "land_cover_types" for r in lineage):
        raise ValueError("Duplicate LandClim I source cell/window")
    features = json.loads((repository / SOURCE).read_text())["features"]
    first: dict[tuple[str, str], dict[str, Any]] = {}
    for feature in features:
        p = feature["properties"]
        if p.get("dataset_id") != "897303" or p.get("country") != "Sweden":
            continue
        cell = landclim_i_cells.physical_cell_key(feature["geometry"])
        key = (cell, p["time_label"])
        if key in first or key[1] not in WINDOWS:
            raise ValueError("Duplicate or unknown LandClim I cell/window")
        parent = native.get(("897303", *key))
        locator = locators.get(key)
        if parent is None or locator is None:
            raise ValueError("LandClim I native cell/window absent")
        owner = parent["properties"]
        assert isinstance(owner, dict)
        if (
            p["value_unit"] != "proportion_of_grid_cell"
            or p["reconstruction_values"] != owner["reconstruction_values"]
            or p["standard_errors"] != owner["standard_errors"]
            or p["country"] != owner["country"]
            or feature["geometry"] != parent["geometry"]
        ):
            raise ValueError(
                "LandClim I normalized source differs from native workbook"
            )
        first[key] = {
            "grid": locator["source_grid_id"],
            "mean": p["reconstruction_values"]["land_cover_types"]["Open Grass/Herb"],
            "se": p["standard_errors"]["land_cover_types"]["Open Grass/Herb"],
            "unit": p["value_unit"],
            "status": "eligible",
            "locator": locator,
        }
    selected_native = {
        (physical, window)
        for (dataset, physical, window), feature in native.items()
        if dataset == "897303"
        and cast(dict[str, Any], feature["properties"])["country"] == "Sweden"
    }
    if set(first) != selected_native:
        raise ValueError("LandClim I Swedish-centre inventory differs from source")
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    physical_keys = {}
    for feature in features:
        properties = feature["properties"]
        if (
            properties.get("dataset_id") != "937075"
            or properties.get("country") != "Sweden"
        ):
            continue
        source_key = (
            str(properties["parent_grid_record_id"]),
            properties["time_start_bp"],
            properties["time_end_bp"],
        )
        if source_key in physical_keys:
            raise ValueError("Duplicate LandClim II grid/window")
        physical_keys[source_key] = landclim_i_cells.physical_cell_key(
            feature["geometry"]
        )
    second: dict[tuple[str, str], dict[str, Any]] = {}
    for c in cells:
        window = f"{c.younger_bp}-{c.older_bp} BP"
        if window not in WINDOWS:
            continue
        key = (physical_keys[(c.grid_id, c.younger_bp, c.older_bp)], window)
        if key in second:
            raise ValueError("Duplicate LandClim II physical cell/window")
        second[key] = {
            "grid": c.grid_id,
            "mean": c.estimates["OL"] if math.isfinite(c.estimates["OL"]) else None,
            "se": c.standard_errors["OL"]
            if math.isfinite(c.standard_errors["OL"])
            else None,
            "unit": "percentage_cover",
            "status": c.status,
            "quality": c.quality,
            "reason": c.reason,
        }
    rows = join(first, second)
    if hashes() != before:
        raise ValueError("LandClim source identity changed during comparison")
    summary = []
    for window in WINDOWS:
        members = [r for r in rows if r["window"] == window]
        values = [r["difference_pp"] for r in members if r["difference_pp"] is not None]
        summary.append(
            {
                "window": window,
                "dispositions": dict(Counter(r["status"] for r in members)),
                "median_difference_pp": median(values) if values else None,
                "minimum_difference_pp": min(values) if values else None,
                "maximum_difference_pp": max(values) if values else None,
            }
        )
    return {
        "schema": "landclim-native-label-correspondence.v1",
        "source_sha256": before,
        "rows": rows,
        "windows": summary,
        "scope": "Swedish-centre modeled source labels on equal derived cells and printed windows; taxon membership, contributors, endpoint rules and cross-edition uncertainty are not harmonized. Neither source is an independent vegetation observation.",
    }


def main() -> None:
    """Print source-bound matched and unmatched cross-edition rows as JSON."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.repository), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
