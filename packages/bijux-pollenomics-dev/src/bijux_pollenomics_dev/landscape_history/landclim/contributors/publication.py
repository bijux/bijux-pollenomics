"""Publish the source-qualified grid sequence account and its receipt."""

from __future__ import annotations

import argparse
import csv
import hashlib
from io import StringIO
import json
import math
from pathlib import Path
import subprocess
from typing import Any, cast
import xml.etree.ElementTree as ET

from ..inputs import SOURCE_PATHS, load_cells
from ..source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells
from .records import build_rows, workbook_sequences

WORKBOOK = "data/landclim/raw/landclim_ii_site_metadata.xlsx"
GRID = "reports/science/swedish-landscape-history/cell-dispositions.csv"
HISTORIES = "reports/science/swedish-landscape-history/cell-histories/receipt.json"
CONTRAST = (
    "reports/science/swedish-landscape-history/contrast-calendar/contrast-calendar.csv"
)
RAW_GRID = "data/landclim/raw/landclim_ii_reveals_results.zip"
QUALITY = "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx"
INPUTS = (WORKBOOK, GRID, HISTORIES, CONTRAST, RAW_GRID, QUALITY)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_sources(captured: dict[str, bytes], rows: list[dict[str, Any]]) -> int:
    """Compare all grid rows and both adjacent contrasts with retained receipts."""
    history = json.loads(captured[HISTORIES])
    expected = history["published_source_sha256"]
    for path in (WORKBOOK, RAW_GRID, QUALITY):
        if _digest(captured[path]) != expected[path]:
            raise ValueError(f"Published source identity differs: {path}")
    if _digest(captured[GRID]) != history["source_identity"][GRID]:
        raise ValueError("Cell dispositions differ from their source receipt")
    histories = {
        (str(r["grid_id"]), int(r["younger_bp"]), int(r["older_bp"])): r
        for group in history["histories"].values()
        for r in group
    }
    observed = {(r["grid_id"], r["younger_bp"], r["older_bp"]): r for r in rows}
    if len(histories) != len(rows) or observed.keys() != histories.keys():
        raise ValueError("Published cell-window roster differs from receipt")
    for key, row in observed.items():
        ref = histories[key]
        for field, old in (
            ("grid_status", "status"),
            ("quality", "quality"),
            ("source_OL_percent", "source_OL"),
            ("source_AL_percent", "source_AL"),
        ):
            if row[field] != ref[old]:
                raise ValueError(f"Published cell {key} differs in {field}")
    contrast = list(csv.DictReader(StringIO(captured[CONTRAST].decode())))
    expected_pairs = {(0, 100, 100, 350), (350, 700, 700, 1200)}
    seen = set()
    for item in contrast:
        if item["row_type"] != "adjacent" or item["metric"] not in {
            "source_OL",
            "source_AL",
        }:
            continue
        bounds = tuple(
            int(item[name])
            for name in (
                "younger_start_bp",
                "younger_end_bp",
                "older_start_bp",
                "older_end_bp",
            )
        )
        if bounds not in expected_pairs:
            continue
        grid = item["grid_id"]
        key = (grid, bounds, item["metric"])
        if key in seen:
            raise ValueError("Duplicate published comparison")
        seen.add(key)
        younger = observed[(grid, bounds[0], bounds[1])]
        older = observed[(grid, bounds[2], bounds[3])]
        field = item["metric"] + "_percent"
        valid = younger["grid_status"] == older["grid_status"] == "eligible"
        if not valid:
            if item["change_pp"]:
                raise ValueError("Unavailable comparison has a numerical result")
            value = None
        else:
            value = younger[field] - older[field]
            if not item["change_pp"] or not math.isclose(
                value, float(item["change_pp"]), rel_tol=0, abs_tol=2e-12
            ):
                raise ValueError("Published comparison differs from grid rows")
        younger[item["metric"] + "_change_pp"] = value
        younger[item["metric"] + "_comparison_status"] = (
            "available" if valid else "unavailable"
        )
    if len(seen) != len({r["grid_id"] for r in rows}) * 4:
        raise ValueError("Both grid comparisons do not cover the grid roster")
    return len(seen)


def validate_native_cells(repository: Path, rows: list[dict[str, Any]]) -> None:
    """Reconcile all disposition rows to the maintained raw-source owner."""
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    expected = {(c.grid_id, c.younger_bp, c.older_bp): c for c in cells}
    observed = {(r["grid_id"], r["younger_bp"], r["older_bp"]): r for r in rows}
    if len(observed) != len(rows) or observed.keys() != expected.keys():
        raise ValueError("Disposition population differs from raw-source owner")
    for key, cell in expected.items():
        row = observed[key]
        if row["grid_status"] != cell.status or row["quality"] != cell.quality:
            raise ValueError(f"Disposition status differs from raw-source owner: {key}")
        for metric in ("OL", "AL"):
            value = cell.estimates[metric] if cell.status == "eligible" else None
            if row[f"source_{metric}_percent"] != value:
                raise ValueError(
                    f"Disposition value differs from raw-source owner: {key} {metric}"
                )


def _figure(rows: list[dict[str, Any]]) -> bytes:
    grids = sorted({r["grid_id"] for r in rows}, key=int)
    windows = sorted({(r["younger_bp"], r["older_bp"]) for r in rows})
    lookup = {(r["grid_id"], r["younger_bp"], r["older_bp"]): r for r in rows}
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 1000 {80 + 25 * len(grids)}",
            "role": "img",
            "aria-labelledby": "title desc",
        },
    )
    ET.SubElement(
        svg, "title", {"id": "title"}
    ).text = "Reported sequence availability by Swedish-centred grid and source window"
    ET.SubElement(
        svg, "desc", {"id": "desc"}
    ).text = "Numbers count workbook rows marked L or B. A dash is unmarked, not a known absence. Historical fit participation remains unknown."
    ET.SubElement(
        svg, "text", {"x": "10", "y": "20"}
    ).text = (
        "Workbook L/B marks per grid-window (years BP); not verified fit contributors"
    )
    for j, (younger, older) in enumerate(windows):
        ET.SubElement(
            svg,
            "text",
            {
                "x": str(100 + j * 35),
                "y": "55",
                "font-size": "7",
                "transform": f"rotate(-35 {100 + j * 35} 55)",
            },
        ).text = f"{younger}–{older}"
    for i, grid in enumerate(grids):
        y = 75 + 25 * i
        ET.SubElement(
            svg, "text", {"x": "10", "y": str(y + 12), "font-size": "10"}
        ).text = grid
        for j, (younger, older) in enumerate(windows):
            r = lookup[(grid, younger, older)]
            label = (
                str(sum(item["flag"] in {"L", "B"} for item in r["workbook_roster"]))
                if r["workbook_roster"]
                else "?"
            )
            e = ET.SubElement(svg, "g")
            ET.SubElement(
                e, "title"
            ).text = f"Grid {grid}, {younger}–{older} BP: {label} marked rows; {len(r['unknown'])} unmarked or unknown; historical membership unknown"
            ET.SubElement(
                e,
                "rect",
                {
                    "x": str(95 + j * 35),
                    "y": str(y),
                    "width": "30",
                    "height": "19",
                    "fill": "#dcecf3" if r["candidate"] else "#f2f2f2",
                    "stroke": "#777",
                },
            )
            ET.SubElement(
                e,
                "text",
                {
                    "x": str(110 + j * 35),
                    "y": str(y + 13),
                    "text-anchor": "middle",
                    "font-size": "9",
                },
            ).text = label
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def _encode_products(rows: list[dict[str, Any]]) -> dict[str, bytes]:
    """Encode the same evidence rows used by the production publisher."""
    import importlib

    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")

    fields = sorted({key for row in rows for key in row})
    serial = [
        {
            key: json.dumps(row[key], sort_keys=True, ensure_ascii=False)
            if isinstance(row.get(key), list)
            else row.get(key)
            for key in fields
        }
        for row in rows
    ]
    table = pa.Table.from_pylist(serial)
    for name in ("confirmed_membership_changed", "membership_exhaustive"):
        if name in table.column_names:
            index = table.column_names.index(name)
            table = table.set_column(
                index,
                name,
                pa.array([row.get(name) for row in serial], type=pa.bool_()),
            )
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink)
    return {
        "contributor-turnover.parquet": sink.getvalue().to_pybytes(),
        "source-strips.svg": _figure(rows),
    }


def publish(repository: Path, destination: Path) -> None:
    """Create a fresh release from captured and rechecked published inputs."""
    from bijux_pollenomics.collection.sources.landclim import publication_rows
    from bijux_pollenomics.core.filesystem import read_regular_file
    from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

    from .. import inputs, source_correspondence
    from . import records

    repository = repository.resolve()
    destination = destination.resolve()
    if not destination.is_relative_to(repository) or destination.exists():
        raise ValueError("A new destination inside the repository is required")
    owner_paths = {
        "publication": (
            Path(__file__),
            repository
            / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/contributors/publication.py",
        ),
        "records": (
            Path(records.__file__),
            repository
            / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/contributors/records.py",
        ),
        "native_workbook": (
            Path(publication_rows.__file__),
            repository
            / "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/publication_rows.py",
        ),
    }
    owner_paths["grid_input"] = (
        Path(inputs.__file__),
        repository
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/inputs.py",
    )
    owner_paths["grid_correspondence"] = (
        Path(source_correspondence.__file__),
        repository
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/source_correspondence.py",
    )
    owners = {key: path.read_bytes() for key, (path, _) in owner_paths.items()}
    if any(
        owners[key] != expected.read_bytes()
        for key, (_, expected) in owner_paths.items()
    ):
        raise ValueError("Runtime source owners differ from repository")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    if (
        workbook_sequences is not records.workbook_sequences
        or build_rows is not records.build_rows
        or records.native_sheet is not publication_rows.native_sheet
        or load_cells is not inputs.load_cells
        or reconcile_published_cells
        is not source_correspondence.reconcile_published_cells
    ):
        raise ValueError("Runtime source callable differs from its owner")
    receipt_path = repository / "data/landclim/raw/landclim_sources.json"
    raw_receipt = read_regular_file(receipt_path, max_bytes=1_000_000)
    assets = json.loads(raw_receipt)["assets"]
    filenames = [asset["filename"] for asset in assets]
    if any(not isinstance(name, str) or Path(name).name != name for name in filenames):
        raise ValueError("Unsafe raw source filename")
    source_paths = set(INPUTS) | set(SOURCE_PATHS) | {str(PREDECESSOR_RECEIPT)}
    source_paths.update("data/landclim/raw/" + name for name in filenames)
    callable_contract = (
        ("workbook_sequences", workbook_sequences, records, owner_paths["records"][0]),
        ("build_rows", build_rows, records, owner_paths["records"][0]),
        (
            "native_sheet",
            records.native_sheet,
            publication_rows,
            owner_paths["native_workbook"][0],
        ),
        ("load_cells", load_cells, inputs, owner_paths["grid_input"][0]),
        (
            "reconcile_published_cells",
            reconcile_published_cells,
            source_correspondence,
            owner_paths["grid_correspondence"][0],
        ),
    )
    own_callables = {
        name: globals()[name]
        for name in (
            "validate_sources",
            "validate_native_cells",
            "_encode_products",
            "_figure",
            "_digest",
        )
    }

    code_objects = {
        id(function): function.__code__ for _, function, _, _ in callable_contract
    }
    code_objects.update(
        {id(function): function.__code__ for function in own_callables.values()}
    )

    def check_callables() -> None:
        for name, function, owner, path in callable_contract:
            if (
                getattr(owner, name, None) is not function
                or getattr(function, "__module__", None) != owner.__name__
                or Path(function.__code__.co_filename).resolve() != path.resolve()
                or function.__code__ is not code_objects[id(function)]
            ):
                raise ValueError("Source callable has a foreign owner")
        for name, function in own_callables.items():
            if (
                globals()[name] is not function
                or getattr(function, "__module__", None) != __name__
                or Path(function.__code__.co_filename).resolve()
                != Path(__file__).resolve()
                or function.__code__ is not code_objects[id(function)]
            ):
                raise ValueError("Publication callable has a foreign owner")
        if (
            workbook_sequences is not records.workbook_sequences
            or build_rows is not records.build_rows
            or load_cells is not inputs.load_cells
            or reconcile_published_cells
            is not source_correspondence.reconcile_published_cells
            or records.native_sheet is not publication_rows.native_sheet
        ):
            raise ValueError("Source callable alias changed")

    check_callables()
    captured = {
        name: read_regular_file(repository / name, max_bytes=100_000_000)
        for name in sorted(source_paths)
    }
    if captured["data/landclim/raw/landclim_sources.json"] != raw_receipt:
        raise ValueError("Source receipt changed during capture")
    sequences = workbook_sequences(captured[WORKBOOK])
    rows = build_rows(captured[GRID], sequences)
    comparisons = validate_sources(captured, rows)
    validate_native_cells(repository, rows)
    peers = _encode_products(rows)
    if any(
        read_regular_file(repository / name, max_bytes=100_000_000) != data
        for name, data in captured.items()
    ):
        raise ValueError("Published source changed during generation")
    if any(
        path.read_bytes() != owners[key] or expected.read_bytes() != owners[key]
        for key, (path, expected) in owner_paths.items()
    ):
        raise ValueError("Source owner changed during generation")
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip()
        != revision
    ):
        raise ValueError("Repository revision changed during generation")
    receipt = {
        "source": "Fyfe et al. (2021), A full Holocene record of transient gridded vegetation cover in Europe, PANGAEA 937075, CC BY 4.0",
        "source_revision": revision,
        "source_revision_qualification": "observed checkout revision; owner and input bytes rechecked, not an atomic snapshot",
        "owner_sha256": {key: _digest(data) for key, data in owners.items()},
        "source_sha256": {name: _digest(data) for name, data in captured.items()},
        "output_sha256": {name: _digest(data) for name, data in peers.items()},
        "grid_windows": len(rows),
        "comparison_metric_rows": comparisons,
        "units": {
            "source_OL_percent": "percent",
            "source_AL_percent": "percent",
            "change": "percentage points",
            "time": "years BP relative to 1950",
        },
        "participation": "unknown unless independently attested; workbook L/B are availability marks, not model input evidence",
        "outside_workbook_roster": "unknown",
    }
    receipt_bytes = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    with OwnedTreeWriter(destination, max_bytes=16_000_000, max_files=3) as writer:
        for name, data in peers.items():
            writer.write_bytes(name, data)
        if any(
            read_regular_file(repository / name, max_bytes=100_000_000) != data
            for name, data in captured.items()
        ):
            raise ValueError("Published source changed before receipt")
        if any(
            path.read_bytes() != owners[key] or expected.read_bytes() != owners[key]
            for key, (path, expected) in owner_paths.items()
        ):
            raise ValueError("Source owner changed before receipt")
        if (
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repository, text=True
            ).strip()
            != revision
        ):
            raise ValueError("Repository revision changed before receipt")
        check_callables()
        writer.write_bytes("receipt.json", receipt_bytes)
        writer.validate_publication_attachment(destination)
        for name, data in {**peers, "receipt.json": receipt_bytes}.items():
            if read_regular_file(destination / name, max_bytes=16_000_000) != data:
                raise ValueError("Published peer differs from the authored bytes")
        writer.validate_publication_attachment(destination)
        check_callables()


def main() -> None:
    """Generate source-qualified artifacts in a new repository destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    publish(args.repository, args.destination)


if __name__ == "__main__":
    main()
