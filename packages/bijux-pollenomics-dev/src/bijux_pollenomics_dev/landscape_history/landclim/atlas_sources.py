"""Admit the distinct retained source frames used by the Swedish atlas."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows
from bijux_pollenomics_dev.source_completion.neotoma.cereal_window_witness import (
    SOURCE as POLLEN_SOURCE,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_window_witness import (
    source_roster,
)

from .inputs import SOURCE

CELL_TABLE = "reports/science/swedish-landscape-history/cell-dispositions.csv"
CELL_RECEIPT = "reports/science/swedish-landscape-history/cell-histories/receipt.json"
SITE_WORKBOOK = "data/landclim/raw/landclim_ii_site_metadata.xlsx"
HOLDOUT = "docs/report/regions/nordic/swedish-author-target-pollen/report.json"
COVERAGE = "docs/report/regions/nordic/swedish-author-target-pollen/coverage.csv"
COMPONENTS = (
    "reports/science/swedish-landscape-history/component-change/component-change.csv"
)
COMPONENT_RECEIPT = (
    "reports/science/swedish-landscape-history/component-change/receipt.json"
)
POLLEN_ROSTER = (
    "reports/science/pollen-reconstruction/native-cereal-window-witness/roster.json"
)
SOURCE_LOCK = "reports/source-lock.json"


def _sha(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Source file unavailable or not a regular file: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_locked(root: Path, path: str, expected: str) -> bytes:
    source = root / path
    if not source.resolve().is_relative_to(root) or source.is_symlink():
        raise ValueError(f"Source path escapes its repository: {path}")
    contents = source.read_bytes()
    if hashlib.sha256(contents).hexdigest() != expected:
        raise ValueError(f"Source bytes differ from their authority: {path}")
    return contents


def _read_tracked(root: Path, path: str) -> bytes:
    """Bind an authority without its own retained hash to the Git source blob."""
    source = root / path
    if not source.resolve().is_relative_to(root) or source.is_symlink():
        raise ValueError(f"Authority path escapes its repository: {path}")
    retained = subprocess.run(
        ["git", "-C", str(root), "show", f"HEAD:{path}"],
        check=True,
        capture_output=True,
    ).stdout
    if source.read_bytes() != retained:
        raise ValueError(f"Authority differs from its tracked source: {path}")
    return retained


def _native_pollen_geography(source: dict[str, Any]) -> list[float]:
    """Reject a changed native-site identity or point, without crosswalk inference."""
    source_sites = [
        row["site"] for row in source["rows"] if row["site"].get("siteid") == 28872
    ]
    if len(source_sites) != 1:
        raise ValueError("Native pollen site identity is missing or ambiguous")
    source_site = source_sites[0]
    geography = json.loads(source_site["geography"])
    coords = geography.get("coordinates")
    if (
        geography.get("type") != "Point"
        or geography.get("crs", {}).get("properties", {}).get("name") != "EPSG:4326"
        or not isinstance(coords, list)
        or len(coords) != 2
        or coords != [13.4375, 55.57556]
        or source_site.get("sitename") != "Bökesjön"
        or "Sweden" not in source_site.get("geopolitical", [])
    ):
        raise ValueError("Native pollen site geography differs from its source")
    return coords


def source_frames(repository: Path) -> dict[str, Any]:
    """Read retained grids, site metadata and holdout as separate evidence frames.

    The admitted site is source metadata only; it is not a fitted local model.
    Hash checks establish byte identity, not source truth or scientific validity.
    """
    root = repository.resolve()
    lock = json.loads(_read_tracked(root, SOURCE_LOCK))["sources"]
    identity: dict[str, str] = {}

    def read(path: str, digest: str) -> bytes:
        value = _read_locked(root, path, digest)
        identity[path] = digest
        return value

    cell_bytes = read(CELL_TABLE, lock[CELL_TABLE])
    receipt = json.loads(read(CELL_RECEIPT, lock[CELL_RECEIPT]))
    read(SOURCE, receipt["source_identity"][SOURCE])
    if receipt["source_identity"][CELL_TABLE] != identity[CELL_TABLE]:
        raise ValueError("Cell receipt identifies a different source table")
    cells = list(csv.DictReader(cell_bytes.decode("utf-8").splitlines()))
    rows: dict[tuple[str, int, int], dict[str, str]] = {}
    for row in cells:
        key = (row["grid_id"], int(row["younger_bp"]), int(row["older_bp"]))
        if key in rows or key[1] < 0 or key[1] >= key[2]:
            raise ValueError("Duplicate or invalid cell-window identity")
        rows[key] = row
    recorded = receipt["histories"]
    source_rows = {
        (grid, row["younger_bp"], row["older_bp"]): row
        for grid, history in recorded.items()
        for row in history
    }
    if set(rows) != set(source_rows) or len(rows) != sum(map(len, recorded.values())):
        raise ValueError("Cell table and history receipt cover different windows")
    for key, row in rows.items():
        source = source_rows[key]
        for name in ("status", "quality", "reason"):
            if row[name] != source[name]:
                raise ValueError(f"Cell {name} differs from its retained history")
        for name in ("longitude", "latitude", "source_OL", "source_AL"):
            value = None if row[name] == "" else float(row[name])
            if value != source[name]:
                raise ValueError(f"Cell {name} differs from its retained history")

    read(SITE_WORKBOOK, lock[SITE_WORKBOOK])
    sheet = read_xlsx_sheet_rows(root / SITE_WORKBOOK, "LANDCLIMII metadata file")
    sites = {}
    for code, name in (("KAS", "Kassjön"), ("BOKE", "Bökesjön")):
        matches = [row for row in sheet if len(row) > 16 and row[1] == code]
        if len(matches) != 1:
            raise ValueError(f"{code} metadata identity is not unique")
        site = matches[0]
        if site[0] != name or site[2] != "lake" or site[8] != "Sweden":
            raise ValueError("Source site name, type or country differs")
        sites[code] = {
            "id": f"937075:{code}",
            "name": site[0],
            "longitude": float(site[4]),
            "latitude": float(site[5]),
            "source_grid_label": site[7],
            "source_sample_count": int(site[11]),
            "source_window_count": int(site[12]),
            "local_estimate": "unavailable",
        }

    pollen_bytes = read(POLLEN_SOURCE.as_posix(), lock[POLLEN_SOURCE.as_posix()])
    coords = _native_pollen_geography(json.loads(pollen_bytes))
    recorded_roster = json.loads(read(POLLEN_ROSTER, lock[POLLEN_ROSTER]))
    pollen = source_roster(root)
    if any(
        recorded_roster[key] != pollen[key]
        for key in ("rows", "profile", "chronology", "policy")
    ):
        raise ValueError("Pollen roster differs from its source-bound account")
    report = json.loads(read(HOLDOUT, lock[HOLDOUT]))
    coverage = list(
        csv.DictReader(
            read(COVERAGE, report["coverage_sha256"]).decode("utf-8").splitlines()
        )
    )
    if len(coverage) != 1 or coverage[0]["country"] != "SE":
        raise ValueError("Swedish holdout coverage is ambiguous")
    component_receipt = json.loads(_read_tracked(root, COMPONENT_RECEIPT))
    identity[COMPONENT_RECEIPT] = _sha(root / COMPONENT_RECEIPT)
    component_rows = list(
        csv.DictReader(
            read(COMPONENTS, component_receipt["table_sha256"])
            .decode("utf-8")
            .splitlines()
        )
    )
    for path, digest in identity.items():
        if _sha(root / path) != digest:
            raise ValueError(f"Source changed while reading: {path}")
    return {
        "sources": identity,
        "grid_rows": cells,
        "site": sites["KAS"],
        "paired_site": sites["BOKE"],
        "pollen": pollen["rows"],
        "pollen_site": {
            "id": "neotoma:28872:39241:54001",
            "name": "Bökesjön (Neotoma dataset 54001)",
            "longitude": coords[0],
            "latitude": coords[1],
            "source_sample_count": len(pollen["rows"]),
            "source_window_count": None,
        },
        "holdout": {
            **report["country_source_denominators"]["SE"],
            **coverage[0],
        },
        "components": component_rows,
    }
