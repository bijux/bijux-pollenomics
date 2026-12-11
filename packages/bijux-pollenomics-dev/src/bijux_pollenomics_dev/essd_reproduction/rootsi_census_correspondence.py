"""Compare a fresh source-bound ROOTSI census with the retained report."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

from bijux_pollenomics_dev.essd_reproduction.rootsi_feature_census import (
    FLAGS,
    PARTITIONS,
)


def compare(fresh: Sequence[dict[str, Any]], retained: dict[str, Any]) -> None:
    """Refuse changed workbook dispositions and inconsistent report totals.

    A match is replay correspondence, not independent classification or a
    scientific decision that a source row is an admitted pollen sample.
    """
    old = retained["workbooks"]

    def indexed(rows: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        result = {row["archive_member"]: row for row in rows}
        if len(result) != len(rows):
            raise ValueError("Duplicate workbook identity")
        return result

    expected, actual = indexed(old), indexed(fresh)
    if actual.keys() != expected.keys():
        raise ValueError("Workbook populations differ")
    if any(actual[key] != expected[key] for key in expected):
        raise ValueError("Workbook source or row dispositions differ")
    if (
        len(fresh) != retained["retained_workbook_count"]
        or sum(row["bytes"] for row in fresh) != retained["retained_workbook_bytes"]
    ):
        raise ValueError("Workbook count or byte totals differ")
    statuses = Counter(row["status"] for row in fresh)
    if dict(statuses) != retained["status_counts"]:
        raise ValueError("Workbook status totals differ")
    computed = [row for row in fresh if row["status"] == "computed"]
    if any(row["status"] not in {"computed", "refused"} for row in fresh):
        raise ValueError("Census contains a failed workbook")
    mechanical = sum(row["mechanical_row_count"] for row in fresh)
    classified = sum(row["mechanical_row_count"] for row in computed)
    if (mechanical, classified, mechanical - classified) != (
        retained["mechanical_rows"],
        retained["classified_rows"],
        retained["unclassified_mechanical_rows"],
    ):
        raise ValueError("Mechanical or classified row totals differ")
    for field, names, target in (
        ("row_partition", PARTITIONS, "exclusive_row_partition"),
        ("orthogonal_flag_counts", FLAGS, "orthogonal_row_flag_counts"),
    ):
        total = {name: sum(row[field][name] for row in computed) for name in names}
        if total != retained[target]:
            raise ValueError("Retained partition or flag totals differ")
