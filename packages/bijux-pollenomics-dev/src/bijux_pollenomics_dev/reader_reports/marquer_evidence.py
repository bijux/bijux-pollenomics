"""Make a source-bound, standalone Marquer workbook review supplement."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import posixpath
from typing import Any
import xml.etree.ElementTree as ET
from zipfile import ZipFile

WORKBOOK_SHA = "d3076ebfc87a9a8f4bfa08698e49e95bf7c307a89990d1825f1d1ccddf719a05"
WORKBOOK_BYTES = 401595
XLS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def _physical_values(payload: bytes) -> dict[str, Any]:
    """Read only the declared physical cells from the pinned workbook XML."""
    with ZipFile(io.BytesIO(payload)) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relations = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {
            r.attrib["Id"]: r.attrib["Target"]
            for r in relations.findall(PKG + "Relationship")
        }
        sheets = {
            e.attrib["name"]: posixpath.normpath(
                "xl/" + targets[e.attrib[REL + "id"]].lstrip("/")
            )
            for e in workbook.findall(f"{XLS}sheets/{XLS}sheet")
        }
        shared = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        strings = [
            "".join(t.text or "" for t in s.iter(XLS + "t"))
            for s in shared.findall(XLS + "si")
        ]

        def cells(sheet: str, references: set[str]) -> dict[str, str]:
            tree = ET.fromstring(archive.read(sheets[sheet]))
            found: dict[str, str] = {}
            for cell in tree.iter(XLS + "c"):
                ref = cell.get("r", "")
                if ref not in references:
                    continue
                if ref in found:
                    raise ValueError("duplicate workbook cell")
                node = cell.find(XLS + "v")
                if node is None or node.text is None:
                    raise ValueError("missing workbook cell")
                value = node.text
                found[ref] = strings[int(value)] if cell.get("t") == "s" else value
            if set(found) != references:
                raise ValueError("missing workbook cell")
            return found

        mean = cells("REVEALS 36GCs", {"A809", "A815", "Q809", "Q815"})
        error = cells("SE_REVEALS 36GCs", {"A809", "A815", "Q809", "Q815"})
        windows = cells("Code time windows", {"A9", "B9", "A15", "B15"})
        metadata = cells(
            "Metadata",
            {
                f"{col}{row}"
                for row in (84, 85, 142, 143, 144, 145)
                for col in ("B", "D", "E")
            },
        )
    records = []
    for number, name, window_row in ((815, "GC33-14", 15), (809, "GC33-8", 9)):
        if mean[f"A{number}"] != name or error[f"A{number}"] != name:
            raise ValueError("Marquer physical row identity differs")
        if windows[f"B{window_row}"] != name.rsplit("-", 1)[-1]:
            raise ValueError("Marquer physical window code differs")
        records.append(
            {
                "record_id": name,
                "row": number,
                "window": {
                    "code": windows[f"B{window_row}"],
                    "label": windows[f"A{window_row}"],
                    "sheet": "Code time windows",
                    "row": window_row,
                },
                "mean": {"value": mean[f"Q{number}"], "column": 17},
                "standard_error": {"value": error[f"Q{number}"], "column": 17},
            }
        )
    groups = {}
    for key, numbers in (("GC17", (84, 85)), ("GC33", (142, 143, 144, 145))):
        groups[key] = [
            {
                "row": number,
                "site": metadata[f"B{number}"],
                "latitude": metadata[f"D{number}"],
                "longitude": metadata[f"E{number}"],
            }
            for number in numbers
        ]
    return {"records": records, "metadata": groups}


def _workbook_bytes(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Marquer workbook missing or unsafe")
    with path.open("rb") as stream:
        payload = stream.read(WORKBOOK_BYTES + 1)
    if (
        len(payload) != WORKBOOK_BYTES
        or hashlib.sha256(payload).hexdigest() != WORKBOOK_SHA
    ):
        raise ValueError("Marquer workbook identity differs")
    return payload


def verify_packet(output: Path) -> dict[str, Any]:
    """Check workbook identity and independently read its declared XML cells."""
    output = Path(output)
    payload = _workbook_bytes(output / "marquer-workbook.xlsx")
    actual = _physical_values(payload)
    with (output / "source-values.json").open("rb") as stream:
        table = stream.read(65537)
    if len(table) > 65536:
        raise ValueError("Marquer reviewer source table is too large")
    if json.loads(table) != actual:
        raise ValueError("Marquer reviewer source values differ")
    return {"records": len(actual["records"]), "workbook_sha256": WORKBOOK_SHA}


def write_evidence(repository: Path, output: Path) -> dict[str, Any]:
    """Use the existing inventory owner and create a self-contained supplement."""
    root = Path(repository).resolve()
    own = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/reader_reports/marquer_evidence.py"
    )
    if own.is_symlink() or Path(__file__).resolve() != own.resolve():
        raise ValueError("Marquer verifier does not belong to this checkout")
    from bijux_pollenomics.collection.intake import workbooks
    from bijux_pollenomics.collection.sources.landclim import time_windows
    from bijux_pollenomics.collection.sources.landclim.time_windows import (
        marquer,
        marquer_inventory,
        values,
    )
    from bijux_pollenomics.core import text

    for module, relative in (
        (
            time_windows,
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/time_windows/__init__.py",
        ),
        (
            values,
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/time_windows/values.py",
        ),
        (text, "packages/bijux-pollenomics/src/bijux_pollenomics/core/text.py"),
        (
            workbooks,
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py",
        ),
        (
            marquer,
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/time_windows/marquer.py",
        ),
        (
            marquer_inventory,
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/time_windows/marquer_inventory.py",
        ),
    ):
        filename = module.__file__
        if (
            not isinstance(filename, str)
            or Path(filename).resolve() != (root / relative).resolve()
        ):
            raise ValueError("Marquer source owner does not belong to this checkout")
    workbook = root / "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx"
    payload = _workbook_bytes(workbook)
    inventory = marquer_inventory.inventory_marquer_workbook(
        workbook, source_literals=True
    )
    rows = {r["record_id"]: r for r in inventory["records"]}
    windows = {w["code"]: w for w in inventory["windows"]}
    metadata_rows = workbooks.read_xlsx_sheet_rows_bytes(payload, "Metadata")
    records = []
    for number, name, code in ((815, "GC33-14", "14"), (809, "GC33-8", "8")):
        row = rows[name]
        if (
            row["mean_locator"]["row"] != number
            or row["error_locator"]["row"] != number
        ):
            raise ValueError("Marquer inventory row differs")
        records.append(
            {
                "record_id": name,
                "row": number,
                "window": {
                    "code": code,
                    "label": windows[code]["source_label"],
                    **windows[code]["locator"],
                },
                "mean": row["source_literals"]["means"]["Pinus"],
                "standard_error": row["source_literals"]["standard_errors"]["Pinus"],
            }
        )
    groups = {}
    for key, numbers in (("GC17", (84, 85)), ("GC33", (142, 143, 144, 145))):
        groups[key] = [
            {
                "row": n,
                "site": metadata_rows[n - 1][1],
                "latitude": metadata_rows[n - 1][3],
                "longitude": metadata_rows[n - 1][4],
            }
            for n in numbers
        ]
    data = {"records": records, "metadata": groups}
    if _workbook_bytes(workbook) != payload:
        raise ValueError("Marquer workbook changed during extraction")
    if data != _physical_values(payload):
        raise ValueError("Marquer source owner and physical cells differ")
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    (output / "marquer-workbook.xlsx").write_bytes(payload)
    (output / "source-values.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n"
    )
    (output / "verify.py").write_bytes(Path(__file__).read_bytes())
    (output / "README.md").write_text(
        """# Marquer source values\n\nRun `python3.12 verify.py` to check the workbook hash, four source tokens, physical cell locators and source time-window codes. Values are fractions of a grid cell; standard errors are source marginal errors, not intervals for a cross-product contrast. Stored decimal strings do not imply extra measurement precision.\n\nMarquer et al. (2019), PANGAEA 900966, https://doi.org/10.1594/PANGAEA.900966, CC BY 4.0. This permission does not establish rights to underlying pollen. The linked live deposit description says Metadata GPS identify northwest corners; the workbook names sites and GC33 has four rows with three coordinate pairs. GC17 rows straddle 21°E. The live page is not an immutable captured input. The coordinate meaning and common cross-edition support remain unresolved: the inferred extent is not an authoritative polygon, and no vegetation validation or joined estimate follows.\n"""
    )
    verified = verify_packet(output)
    verified["output_sha256"] = {
        name: hashlib.sha256((output / name).read_bytes()).hexdigest()
        for name in (
            "marquer-workbook.xlsx",
            "source-values.json",
            "verify.py",
            "README.md",
        )
    }
    return verified


if __name__ == "__main__":
    print(json.dumps(verify_packet(Path(__file__).resolve().parent), sort_keys=True))
