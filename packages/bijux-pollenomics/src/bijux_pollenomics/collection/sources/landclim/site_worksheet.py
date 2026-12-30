"""Physical worksheet rows and marked temporal support for LandClim sites."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

from ....core.bp_time import BP_WINDOW_PATTERN
from ....core.filesystem import read_regular_file
from ....core.text import clean_optional_text
from ...intake.bounded_workbooks import CapturedWorkbook, list_xlsx_sheet_names
from .publication_rows import native_sheet


@dataclass(frozen=True)
class SiteWorksheet:
    """The selected sheet and physical rows from one immutable workbook read."""

    workbook: str
    sha256: str
    sheet: str
    rows: tuple[tuple[int, dict[str, str]], ...]

    def locator(self, row: int) -> str:
        """Name the exact physical source row."""
        return f"{self.workbook}#{self.sheet}!{row}"

    def owner(self, row: int) -> dict[str, object]:
        """Describe the workbook row without equating distinct source occurrences."""
        return {
            "path": f"data/landclim/raw/{self.workbook}",
            "sha256": self.sha256,
            "sheet": self.sheet,
            "row": row,
        }


def read_site_worksheet(path: Path, names: tuple[str, ...]) -> SiteWorksheet:
    """Accept exactly one named worksheet and keep its native row addresses."""
    payload = read_regular_file(
        path.parent.resolve(strict=True) / path.name, max_bytes=16 * 1024**2
    )
    actual = list_xlsx_sheet_names(CapturedWorkbook(path.name, payload))
    sheets = [name for name in actual if name in names]
    if len(sheets) != 1:
        raise ValueError(
            f"LandClim site sheet ownership is missing or ambiguous: {path.name}"
        )
    sheet = sheets[0]
    return SiteWorksheet(
        path.name,
        sha256(payload).hexdigest(),
        sheet,
        tuple(
            (row, cells)
            for row, cells, _ in native_sheet(payload, sheet, include_formats=False)
        ),
    )


@dataclass(frozen=True)
class SiteWindow:
    """A literal worksheet label and its validated BP window."""

    column: str
    label: str
    younger_bp: int
    older_bp: int

    def support(self, marker: str) -> dict[str, object]:
        """Retain the marked column, literal window and basin marker separately."""
        return {
            "column": self.column,
            "source_label": self.label,
            "marker": marker,
            "younger_bp": self.younger_bp,
            "older_bp": self.older_bp,
        }


def _column_order(column: str) -> int:
    order = 0
    for letter in column:
        order = order * 26 + ord(letter) - ord("A") + 1
    return order


def site_windows(sheet: SiteWorksheet) -> tuple[dict[str, SiteWindow], set[str]]:
    """Validate the physical window columns without inferring unmarked support."""
    headers = dict(sheet.rows)
    if 1 not in headers or 2 not in headers:
        raise ValueError(
            f"LandClim I site window header is missing: {sheet.locator(2)}"
        )
    boundary = [
        _column_order(column)
        for column, value in headers[1].items()
        if _column_order(column) > 8
        and clean_optional_text(value) == "No. of dates for model (*incl. top)"
    ]
    if len(boundary) > 1:
        raise ValueError(
            f"LandClim I site window boundary is ambiguous: {sheet.locator(1)}"
        )
    window_columns = {
        column
        for cells in headers.values()
        for column in cells
        if 8 <= _column_order(column) < (boundary[0] if boundary else float("inf"))
    }
    if not boundary:
        end = max(
            (
                _column_order(column)
                for column, label in headers[2].items()
                if clean_optional_text(label)
            ),
            default=7,
        )
        window_columns = {
            column for column in window_columns if _column_order(column) <= end
        }
    windows: dict[str, SiteWindow] = {}
    seen: set[tuple[int, int]] = set()
    for column in sorted(window_columns, key=_column_order):
        label = headers[2].get(column, "")
        text = clean_optional_text(label).replace(" cal ", " ")
        if not text:
            continue
        match = BP_WINDOW_PATTERN.fullmatch(text)
        if match is None:
            raise ValueError(
                f"Malformed LandClim I site window at {sheet.locator(2)} column {column}"
            )
        younger, older = int(match["start"]), int(match["end"])
        if not 0 <= younger < older <= 2**53 - 1:
            raise ValueError(
                f"Invalid LandClim I site window bounds at {sheet.locator(2)} column {column}"
            )
        if (younger, older) in seen:
            raise ValueError(
                f"Duplicate LandClim I site window at {sheet.locator(2)} column {column}"
            )
        seen.add((younger, older))
        windows[column] = SiteWindow(column, label, younger, older)
    return windows, window_columns


def site_row_digest(cells: dict[str, str], windows: dict[str, SiteWindow]) -> str:
    """Bind literal cells and window assignments for cross-workbook comparison."""
    return sha256(
        json.dumps(
            [
                {column: value for column, value in cells.items() if value},
                {column: window.label for column, window in windows.items()},
            ],
            ensure_ascii=False,
            sort_keys=True,
        ).encode()
    ).hexdigest()


def marquer_grid_group(label: str, locator: str) -> str:
    """Recognize the native Marquer group headings before reading the site row."""
    match = re.fullmatch(r"GC-([1-9]|[12][0-9]|3[0-6])", label)
    if match is None:
        raise ValueError(f"Unsupported Marquer group heading at {locator}: {label}")
    return f"GC{match[1]}"
