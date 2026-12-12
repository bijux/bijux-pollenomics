"""Check recorded ROOTSI row identities without reinterpreting workbooks.

The retained census profile admits only contiguous populated row spans. These
checks use that declared condition and the saved anomaly row numbers; they do
not independently authenticate workbook interpretation or biological counts.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics_dev.essd_reproduction.rootsi_feature_census import (
    FLAGS,
    PARTITIONS,
)

REPORT = Path(
    "reports/science/publication-correspondence/rootsi-feature-census/report.json"
)
REPORT_SHA256 = "4a1b0834f41446a3ddbfbd992fa5f2d0572c95a49d008402c1fa935c2cafe40d"
UNCLASSIFIED = "unclassified_header"


def _number(value: object, name: str) -> int:
    if type(value) is not int or not 0 <= value <= 65536:
        raise ValueError(f"Invalid {name}")
    return value


def _row_set(value: object, roster: set[int], name: str) -> set[int]:
    if type(value) is not list:
        raise ValueError(f"Invalid row list: {name}")
    numbers = [_number(row, name) for row in value]
    result = set(numbers)
    if len(result) != len(numbers) or not result <= roster:
        raise ValueError(f"Duplicate or out-of-range row: {name}")
    return result


def project(
    report: dict[str, Any],
) -> dict[tuple[str, str, str, int], tuple[str, frozenset[str]]]:
    """Project a unique workbook/sheet/row roster and orthogonal flags."""
    books = report["workbooks"]
    if type(books) is not list or not books:
        raise ValueError("Workbook roster must be nonempty")
    members: set[str] = set()
    result: dict[tuple[str, str, str, int], tuple[str, frozenset[str]]] = {}
    counts: Counter[str] = Counter()
    flags: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    for book in books:
        member, digest, sheet = book["archive_member"], book["sha256"], book["sheet"]
        if (
            type(member) is not str
            or not member
            or member in members
            or type(digest) is not str
            or re.fullmatch(r"[0-9a-f]{64}", digest) is None
            or type(sheet) is not str
            or not sheet
        ):
            raise ValueError("Invalid or duplicate workbook identity")
        members.add(member)
        first = _number(book["first_data_row_number"], "first row")
        last = _number(book["last_data_row_number"], "last row")
        count = _number(book["mechanical_row_count"], "row count")
        if first == 0 or first > last or last - first + 1 != count:
            raise ValueError("Declared mechanical row span is not contiguous")
        roster = set(range(first, last + 1))
        status = book["status"]
        if type(status) is not str:
            raise ValueError("Invalid workbook status")
        statuses[status] += 1
        if status == "refused":
            if (
                book["reason"] != "ambiguous_feature_header_roles"
                or book["row_partition"] is not None
                or book["anomaly_row_numbers"] is not None
            ):
                raise ValueError("Invalid refused-header disposition")
            dispositions = {UNCLASSIFIED: roster}
            flag_rows: dict[str, set[int]] = {}
        elif status == "computed":
            anomaly = book["anomaly_row_numbers"]
            partition = book["row_partition"]
            occupied: set[int] = set()
            dispositions = {}
            for name in PARTITIONS[1:]:
                selected = _row_set(anomaly[name], roster, name)
                if selected & occupied or _number(partition[name], name) != len(
                    selected
                ):
                    raise ValueError("Overlapping or inconsistent row partition")
                dispositions[name] = selected
                occupied |= selected
            positive = roster - occupied
            if _number(partition[PARTITIONS[0]], PARTITIONS[0]) != len(positive):
                raise ValueError("Positive row complement differs")
            dispositions[PARTITIONS[0]] = positive
            flag_rows = {}
            for name in FLAGS:
                selected = _row_set(anomaly[name], roster, name)
                if _number(book["orthogonal_flag_counts"][name], name) != len(selected):
                    raise ValueError("Orthogonal flag count differs")
                flag_rows[name] = selected
                flags[name] += len(selected)
        else:
            raise ValueError("Unknown workbook status")
        for category, rows in dispositions.items():
            counts[category] += len(rows)
            for row in rows:
                key = (member, digest, sheet, row)
                if key in result:
                    raise ValueError("Duplicate row identity")
                result[key] = (
                    category,
                    frozenset(
                        name for name, numbers in flag_rows.items() if row in numbers
                    ),
                )
    for name in (
        "retained_workbook_count",
        "mechanical_rows",
        "classified_rows",
        "unclassified_mechanical_rows",
    ):
        _number(report[name], name)
    for name, values in (
        ("status_counts", statuses),
        ("exclusive_row_partition", {key: counts[key] for key in PARTITIONS}),
        ("orthogonal_row_flag_counts", {key: flags[key] for key in FLAGS}),
    ):
        recorded = report[name]
        if type(recorded) is not dict or recorded.keys() != values.keys():
            raise ValueError(f"Invalid {name}")
        for label in values:
            _number(recorded[label], label)
    if (
        len(books) != report["retained_workbook_count"]
        or dict(statuses) != report["status_counts"]
        or len(result) != report["mechanical_rows"]
        or len(result) - counts[UNCLASSIFIED] != report["classified_rows"]
        or counts[UNCLASSIFIED] != report["unclassified_mechanical_rows"]
        or {name: counts[name] for name in PARTITIONS}
        != report["exclusive_row_partition"]
        or {name: flags[name] for name in FLAGS} != report["orthogonal_row_flag_counts"]
    ):
        raise ValueError("Recorded census totals differ from row identities")
    return result


def compare_rows(reference: dict[str, Any], candidate: dict[str, Any]) -> None:
    """Reject identity or category/flag changes even when totals stay equal."""
    if project(reference) != project(candidate):
        raise ValueError("Recorded source row identity or disposition changed")


def retained_report(repository: Path) -> dict[str, Any]:
    """Read the exact retained census report, not private workbook content."""
    raw = (repository / REPORT).read_bytes()
    if hashlib.sha256(raw).hexdigest() != REPORT_SHA256:
        raise ValueError("Retained census report identity differs")
    result = json.loads(raw)
    if type(result) is not dict:
        raise ValueError("Retained census report must be an object")
    return result
