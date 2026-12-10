"""Apply declared field roles to a private chronology disposition successor.

Run this module with the original disposition CSV, chronology-screen CSV,
workbook directory, and a private JSON decision file. The JSON object has
``schema_version`` set to ``rootsi-field-role-decisions.v1``, a nonempty
``review_reference``, ``register_sha256`` and ``screen_sha256`` from
``input_identity`` on the ordered parsed CSV rows, and a ``decisions`` list.
Each decision identifies ``workbook``, normalized ``heading``, ``role``
(``age``, ``pollen``, or ``unknown``), and zero-based ``sheet_index``,
``header_row``, and ``column_index``. Roles omitted from the list are unknown.

These are caller declarations concerning screened comparisons, not a complete
field inventory or proof of chronology equivalence. Keep inputs and output
private; the command requires an absent, ignored artifact destination.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
from typing import Any
import unicodedata

from bijux_pollenomics.collection.sources.rootsi.cells.decoding import parser
from bijux_pollenomics.core.filesystem import BoundedInputTree, OwnedTreeWriter
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError

_LIMIT = 16 * 1024 * 1024
_SCREEN_FIELDS = frozenset(
    {
        "workbook",
        "workbook_age_column",
        "chronology_id",
        "chronology_name",
        "source_age_type",
        "raw_equal_0_05",
        "paired",
        "1950_minus_equal_0_05",
    }
)
_OUTPUTS = ("dispositions.csv", "field-roles.csv", "receipt.json")


def input_identity(rows: list[dict[str, str]]) -> str:
    """Bind decisions to the complete ordered parsed input, not a label alone."""
    encoded = json.dumps(
        rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _statement(row: dict[str, str]) -> str:
    label = row["workbook_age_column"]
    paired = row["paired"] if "ad/bc" in label else "not tested"
    return (
        f"{label} vs {row['chronology_id']} {row['chronology_name']} "
        f"[{row['source_age_type']}]: raw {row['raw_equal_0_05']}/{row['paired']}; "
        f"1950-minus {row['1950_minus_equal_0_05']}/{paired}"
    )


def build_successor(
    register: list[dict[str, str]],
    screen: list[dict[str, str]],
    decisions: dict[str, object],
) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, object]]:
    """Apply caller-declared roles without treating historical labels as authority."""
    if (
        set(decisions)
        != {
            "schema_version",
            "review_reference",
            "register_sha256",
            "screen_sha256",
            "decisions",
        }
        or decisions["schema_version"] != "rootsi-field-role-decisions.v1"
    ):
        raise ValueError("Field-role decision schema differs")
    if (
        not isinstance(decisions["review_reference"], str)
        or not decisions["review_reference"].strip()
    ):
        raise ValueError("A caller-declared review reference is required")
    if decisions["register_sha256"] != input_identity(register) or decisions[
        "screen_sha256"
    ] != input_identity(screen):
        raise ValueError("Declared input identity differs")
    if not register or any(
        not {"workbook", "workbook_sha256", "age_disposition"} <= row.keys()
        for row in register
    ):
        raise ValueError("Disposition inventory is incomplete")
    names = [row["workbook"] for row in register]
    if any(not name for name in names) or len(names) != len(set(names)):
        raise ValueError("Disposition owners must be unique")
    if any(not row.keys() >= _SCREEN_FIELDS for row in screen):
        raise ValueError("Chronology screen fields are incomplete")
    if any("field_role" in row for row in screen):
        raise ValueError("Chronology screen already contains a role field")
    if any(
        row["workbook"] not in names or not row["workbook_age_column"] for row in screen
    ):
        raise ValueError("Chronology field owner or heading differs")
    identities = [
        tuple(
            row[key]
            for key in (
                "workbook",
                "workbook_age_column",
                "chronology_id",
                "chronology_name",
                "source_age_type",
            )
        )
        for row in screen
    ]
    if len(identities) != len(set(identities)):
        raise ValueError("Chronology field identity is ambiguous")
    available = {(row["workbook"], row["workbook_age_column"]) for row in screen}
    entries = decisions["decisions"]
    if not isinstance(entries, list):
        raise ValueError("Field-role decisions must be a list")
    by_field: dict[tuple[str, str], str] = {}
    for item in entries:
        if not isinstance(item, dict) or set(item) != {
            "workbook",
            "heading",
            "role",
            "sheet_index",
            "header_row",
            "column_index",
        }:
            raise ValueError("Field-role decision fields differ")
        owner, heading, role = item["workbook"], item["heading"], item["role"]
        if not all(isinstance(v, str) and v for v in (owner, heading, role)):
            raise ValueError("Field-role decision identity is invalid")
        if any(
            type(item[key]) is not int or item[key] < 0
            for key in ("sheet_index", "header_row", "column_index")
        ):
            raise ValueError("Field-role physical column witness is invalid")
        key = (owner, heading)
        if (
            key not in available
            or key in by_field
            or role not in {"age", "pollen", "unknown"}
        ):
            raise ValueError(
                "Field-role decision is duplicate, unrelated or unsupported"
            )
        by_field[key] = role
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    role_rows = []
    for row in screen:
        role = by_field.get((row["workbook"], row["workbook_age_column"]), "unknown")
        groups[row["workbook"]].append({**row, "field_role": role})
        role_rows.append({**row, "field_role": role})
    successor = []
    changed = 0
    for original in register:
        row = dict(original)
        entries_for_owner = groups.get(row["workbook"], [])
        if entries_for_owner:
            historical = " | ".join(_statement(item) for item in entries_for_owner)
            if row["age_disposition"] != historical:
                raise ValueError("Historical disposition does not match its screen")
            accepted = [
                _statement(item)
                for item in entries_for_owner
                if item["field_role"] == "age"
            ]
            unknown = any(item["field_role"] == "unknown" for item in entries_for_owner)
            replacement = " | ".join(accepted) or "No declared age-field comparison."
            if unknown:
                replacement += " Undeclared field roles remain unknown."
            row["age_disposition"] = replacement
            changed += replacement != historical
        else:
            row["age_disposition"] += (
                " Historical disposition not requalified; no screened comparison."
            )
            changed += 1
        successor.append(row)
    counts = Counter(row["field_role"] for row in role_rows)
    return (
        successor,
        role_rows,
        {
            "schema_version": "rootsi-private-field-roles.v1",
            "field_roles": dict(sorted(counts.items())),
            "changed_register_rows": changed,
            "review_status": "caller_declared_not_independently_verified",
            "review_reference": decisions["review_reference"],
            "chronology_equivalence": "not_established",
            "pollen_count_reconciliation_performed": False,
            "scope": "Screened comparisons only; not a complete workbook field inventory.",
            "workbook_binding": "not_verified_by_structural_builder",
            "register_sha256": input_identity(register),
            "screen_sha256": input_identity(screen),
        },
    )


def _csv_bytes(rows: list[dict[str, str]]) -> bytes:
    if not rows or any(set(row) != set(rows[0]) for row in rows):
        raise ValueError("Output rows do not share one schema")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def write_successor(
    repository: Path,
    output: Path,
    register: list[dict[str, str]],
    roles: list[dict[str, str]],
    receipt: dict[str, object],
) -> None:
    """Write private results only to a new ignored artifact directory."""
    repository = repository.resolve(strict=True)
    root = subprocess.run(
        ["git", "-C", str(repository), "rev-parse", "--show-toplevel"],
        text=True,
        capture_output=True,
        check=False,
    )
    if root.returncode or Path(root.stdout.strip()).resolve() != repository:
        raise ValueError("Repository must be the Git worktree root")
    try:
        destination = require_absent_artifact_output(repository, output)
    except (OSError, ReportRebuildError) as error:
        raise ValueError("Private output destination is invalid") from error
    for name in _OUTPUTS:
        path = str(destination / name)
        ignored = subprocess.run(
            [
                "git",
                "-C",
                str(repository),
                "check-ignore",
                "--no-index",
                "--quiet",
                path,
            ],
            check=False,
        )
        tracked = subprocess.run(
            ["git", "-C", str(repository), "ls-files", "--error-unmatch", "--", path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if ignored.returncode != 0 or tracked.returncode != 1:
            raise ValueError("Private output must be ignored and untracked")
    payloads = {
        "dispositions.csv": _csv_bytes(register),
        "field-roles.csv": _csv_bytes(roles),
        "receipt.json": (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode(),
    }
    with OwnedTreeWriter(
        destination, max_bytes=3 * _LIMIT, max_files=len(payloads)
    ) as writer:
        os.chmod(destination, 0o700, follow_symlinks=False)
        writer.validate_attachment()
        for name, content in payloads.items():
            writer.write_bytes(name, content)
        writer.validate_attachment()


def _read(path: Path) -> bytes:
    path = path.absolute()
    with BoundedInputTree(
        path.parent, max_bytes=_LIMIT, max_files=1, selected=path.name
    ) as tree:
        return tree.read(path, max_bytes=_LIMIT)


def _normalized_header(value: object) -> str:
    return " ".join(
        unicodedata.normalize("NFKD", str(value))
        .encode("ascii", "ignore")
        .decode()
        .casefold()
        .split()
    )


def verify_workbook_witnesses(
    workbook_root: Path, register: list[dict[str, str]], decisions: dict[str, object]
) -> None:
    """Bind declared roles to original workbook bytes and physical columns."""
    records = {row["workbook"]: row for row in register}
    entries = decisions.get("decisions")
    if not isinstance(entries, list):
        raise ValueError("Field-role decisions must be a list")
    by_owner: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in entries:
        if not isinstance(item, dict) or not isinstance(item.get("workbook"), str):
            raise ValueError("Field-role decision identity is invalid")
        by_owner[item["workbook"]].append(item)
    root = workbook_root.resolve(strict=True)
    for owner, items in by_owner.items():
        if (
            owner not in records
            or Path(owner).name != owner
            or "\\" in owner
            or not owner.lower().endswith(".xls")
        ):
            raise ValueError("Workbook source identity is invalid")
        payload = _read(root / owner)
        if hashlib.sha256(payload).hexdigest() != records[owner]["workbook_sha256"]:
            raise ValueError("Workbook source identity differs")
        book = parser().open_workbook(file_contents=payload, formatting_info=True)
        try:
            sheets = book.sheets()
            if not sheets:
                raise ValueError("Workbook has no first sheet")
            sheet = sheets[0]
            candidates = []
            for row_index in range(min(8, sheet.nrows)):
                for column_index in range(min(3, sheet.ncols)):
                    header = _normalized_header(
                        sheet.cell(row_index, column_index).value
                    )
                    if (
                        header == "sample"
                        or "sample depth" in header
                        or "depth, cm" in header
                    ):
                        candidates.append((row_index, column_index))
            if len(candidates) != 1:
                raise ValueError("Workbook depth-header selection is ambiguous")
            header_row, depth_column = candidates[0]
            names = [
                _normalized_header(sheet.cell(header_row, i).value)
                for i in range(sheet.ncols)
            ]
            for item in items:
                column = item.get("column_index")
                if (
                    item.get("sheet_index") != 0
                    or item.get("header_row") != header_row
                    or type(column) is not int
                    or not 0 <= column < sheet.ncols
                    or column == depth_column
                    or names[column] != item.get("heading")
                    or names.count(names[column]) != 1
                ):
                    raise ValueError("Workbook physical field witness differs")
        finally:
            book.release_resources()


def _rows(path: Path) -> list[dict[str, str]]:
    stream = io.StringIO(_read(path).decode("utf-8-sig"), newline="")
    reader = csv.DictReader(stream)
    if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise ValueError("CSV field inventory differs")
    rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("CSV row width differs")
    return rows


def main() -> int:
    """Create a caller-declared private successor without changing inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--chronology-screen", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--workbooks", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    register, screen = _rows(args.register), _rows(args.chronology_screen)
    decisions = json.loads(_read(args.decisions))
    if not isinstance(decisions, dict):
        raise ValueError("Field-role decisions must be an object")
    successor, roles, receipt = build_successor(register, screen, decisions)
    verify_workbook_witnesses(args.workbooks, register, decisions)
    entries = decisions["decisions"]
    if not isinstance(entries, list):
        raise ValueError("Field-role decisions must be a list")
    receipt["workbook_binding"] = "declared_fields_only_exact_bytes_and_columns"
    receipt["verified_declared_fields"] = len(entries)
    write_successor(args.repository, args.output, successor, roles, receipt)
    print("Private successor created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
