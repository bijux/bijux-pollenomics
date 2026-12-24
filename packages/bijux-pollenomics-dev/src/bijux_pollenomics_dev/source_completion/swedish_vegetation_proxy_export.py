"""Export source-bound Swedish vegetation proxies from retained historical rows."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from math import isfinite
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.fieldwork.land_use.vegetation import (
    BROADLEAVED_TREE_TAXA,
    CONIFER_TAXA,
    vegetation_proxy_values,
)

PRODUCT = Path("docs/report/countries/sweden/sweden_land_use_synthesis_v66.json")
SOURCE = Path("data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson")
PINS = {
    PRODUCT: "c9aa7a1a57aabd0673c4411677da29b8add4a8d604c5db30aab6003a2a4d0380",
    SOURCE: "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e",
}
FIELDS = (
    "target_name",
    "landclim_grid_record_id",
    "landclim_record_id",
    "time_start_bp",
    "time_end_bp",
    "quality_class",
    "reported_forest_cover_percent",
    "source_tree_shrub_cover_percent",
    "tree_assigned_cover_percent",
)


def _read_pinned(root: Path, path: Path) -> dict[str, Any]:
    raw = (root / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[path]:
        raise ValueError(f"Retained source identity differs: {path}")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError(f"Retained source is not an object: {path}")
    return value


def build_rows(product: dict[str, Any], source: dict[str, Any]) -> list[dict[str, Any]]:
    """Join target/windows to native source cells without merging repeated owners."""
    cells: dict[str, dict[str, Any]] = {}
    for feature in source["features"]:
        cell = feature["properties"]
        identity = cell["record_id"]
        if identity in cells:
            raise ValueError("Duplicate LandClim source record identity")
        cells[identity] = cell
    target_windows: set[tuple[str, int, int]] = set()
    target_grids: dict[str, str] = {}
    cell_owners: dict[tuple[str, int, int], str] = {}
    grids: dict[str, set[tuple[int, int]]] = {}
    targets: dict[str, set[tuple[int, int]]] = {}
    result = []
    for row in product["rows"]:
        identity = row["landclim_record_id"]
        if identity not in cells:
            raise ValueError("Target refers to an unavailable LandClim source cell")
        cell = cells[identity]
        target, grid = row["target_name"], row["landclim_grid_record_id"]
        start, end = row["time_start_bp"], row["time_end_bp"]
        key = (target, start, end)
        if key in target_windows:
            raise ValueError("Duplicate target/window identity")
        target_windows.add(key)
        if target in target_grids and target_grids[target] != grid:
            raise ValueError("Target changes LandClim grid owner")
        target_grids[target] = grid
        cell_key = (grid, start, end)
        if cell_key in cell_owners and cell_owners[cell_key] != identity:
            raise ValueError("Grid/window has conflicting LandClim source records")
        cell_owners[cell_key] = identity
        if (grid, start, end, row["quality_class"]) != (
            cell["parent_grid_record_id"],
            cell["time_start_bp"],
            cell["time_end_bp"],
            cell["quality_class"],
        ):
            raise ValueError("Target and LandClim source ownership differ")
        if cell["quality_class"] not in {"high", "low"}:
            raise ValueError("Unavailable source cells cannot yield numeric cover")
        source_proxy, tree_proxy = vegetation_proxy_values(
            cell["reconstruction_values"], available=True
        )
        if source_proxy is None or tree_proxy is None:
            raise ValueError("Available source cell has no proxy values")
        reported = row["forest_cover"]
        if (
            isinstance(reported, bool)
            or not isinstance(reported, (int, float))
            or not isfinite(reported)
            or abs(reported - source_proxy) > 1e-6
        ):
            raise ValueError("Retained display and source proxy disagree")
        window = (start, end)
        grids.setdefault(grid, set()).add(window)
        targets.setdefault(target, set()).add(window)
        result.append(
            {
                "target_name": target,
                "landclim_grid_record_id": grid,
                "landclim_record_id": identity,
                "time_start_bp": start,
                "time_end_bp": end,
                "quality_class": cell["quality_class"],
                "reported_forest_cover_percent": row["forest_cover"],
                "source_tree_shrub_cover_percent": source_proxy,
                "tree_assigned_cover_percent": tree_proxy,
            }
        )
    if (
        len(result) != 150
        or len(targets) != 6
        or set(grids) != {"779", "829"}
        or any(len(windows) != 25 for windows in targets.values())
        or any(len(windows) != 25 for windows in grids.values())
        or len({frozenset(windows) for windows in targets.values()}) != 1
        or len({frozenset(windows) for windows in grids.values()}) != 1
    ):
        raise ValueError("Retained target/grid/window roster is incomplete")
    return sorted(result, key=lambda row: (row["target_name"], row["time_start_bp"]))


def render(root: Path) -> str:
    """Render the complete retained roster using the pinned source generations."""
    rows = build_rows(_read_pinned(root, PRODUCT), _read_pinned(root, SOURCE))
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def render_metadata(root: Path, csv_text: str) -> str:
    """Describe only a table reproduced from the pinned source generations."""
    if csv_text != render(root):
        raise ValueError("Proxy table differs from the pinned source generations")
    metadata = {
        "schema_version": "swedish-vegetation-proxy-export.v1",
        "table_sha256": hashlib.sha256(csv_text.encode("utf-8")).hexdigest(),
        "source_sha256": {str(path): digest for path, digest in PINS.items()},
        "dataset_doi": "https://doi.org/10.1594/PANGAEA.937075",
        "dataset_citation": (
            "Fyfe, Ralph M; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence; "
            "Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie; "
            "LandClimII contributors; Gaillard, Marie-José (2021): A full Holocene "
            "record of transient gridded vegetation cover in Europe [dataset]. PANGAEA, "
            "https://doi.org/10.1594/PANGAEA.937075."
        ),
        "dataset_license": "https://creativecommons.org/licenses/by/4.0/",
        "derivation": "Source ET and ST and the declared operational taxon sums; not local forest measurements.",
        "source_tree_shrub_definition": "ET + ST: source evergreen and summer-green land-cover aggregates, including tall shrubs.",
        "tree_assigned_conifers": list(CONIFER_TAXA),
        "tree_assigned_broadleaved_trees": list(BROADLEAVED_TREE_TAXA),
        "operational_assignment": "Analytical convention; not an authenticated source botanical classification.",
        "cover_unit": "percent",
        "time_unit": "source-defined years BP",
        "target_window_rows": 150,
        "unique_grid_windows": 50,
        "grid_ownership": "Six target rosters share two grids; repeated target rows are not independent grid observations.",
    }
    return json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> None:
    """Write the reproducible proxy table and its provenance metadata."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--metadata-output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve() == args.metadata_output.resolve():
        parser.error("table and metadata outputs must be distinct")
    csv_text = render(args.repository)
    metadata_text = render_metadata(args.repository, csv_text)
    args.output.write_text(csv_text, encoding="utf-8", newline="")
    args.metadata_output.write_text(metadata_text, encoding="utf-8", newline="")


if __name__ == "__main__":
    main()
