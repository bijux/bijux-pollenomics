"""Check retained row identities without reopening restricted workbooks."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.essd_reproduction.rootsi_row_partition import (
    REPORT,
    UNCLASSIFIED,
    compare_rows,
    project,
    retained_report,
)

REPOSITORY = Path(__file__).resolve().parents[4]


@pytest.fixture
def report() -> dict[str, Any]:
    return retained_report(REPOSITORY)


def eke(report: dict[str, Any]) -> dict[str, Any]:
    return next(
        book
        for book in report["workbooks"]
        if book["archive_member"] == "rootsi/EKE.xls"
    )


def test_retained_roster_includes_unclassified_and_orthogonal_flags(
    report: dict[str, Any],
) -> None:
    rows = project(report)
    counts = Counter(category for category, _ in rows.values())
    assert len(rows) == 5170
    assert counts[UNCLASSIFIED] == 301
    assert counts["complete_finite_nonnegative_positive"] == 4820
    assert counts["complete_allzero"] == 17
    assert counts["numeric_with_negative"] == 0
    assert counts["incomplete_or_unsupported"] == 32
    assert sum("noninteger" in flags for _, flags in rows.values()) == 1024
    refused = [book for book in report["workbooks"] if book["status"] == "refused"]
    assert len(refused) == 3
    assert sum(book["mechanical_row_count"] for book in refused) == 301
    eke_rows = [
        (key, value) for key, value in rows.items() if key[0] == "rootsi/EKE.xls"
    ]
    assert len(eke_rows) == 42
    assert (
        sum(value[0] == "complete_finite_nonnegative_positive" for _, value in eke_rows)
        == 25
    )
    compare_rows(report, deepcopy(report))


def test_duplicate_and_out_of_range_rows_refused(report: dict[str, Any]) -> None:
    anomaly = eke(report)["anomaly_row_numbers"]["complete_allzero"]
    anomaly.append(anomaly[0])
    with pytest.raises(ValueError, match="Duplicate or out-of-range"):
        project(report)
    anomaly.pop()
    anomaly[0] = 65536
    with pytest.raises(ValueError, match="Duplicate or out-of-range"):
        project(report)


def test_overlapping_exclusive_dispositions_refused(report: dict[str, Any]) -> None:
    anomaly = eke(report)["anomaly_row_numbers"]
    anomaly["incomplete_or_unsupported"].append(anomaly["complete_allzero"][0])
    with pytest.raises(ValueError, match="Overlapping"):
        project(report)


def test_count_preserving_reassignment_requires_row_identity_comparison(
    report: dict[str, Any],
) -> None:
    candidate = deepcopy(report)
    book = eke(candidate)
    anomaly = book["anomaly_row_numbers"]
    original = anomaly["complete_allzero"][0]
    occupied = set().union(
        *(
            set(anomaly[name])
            for name in (
                "complete_allzero",
                "numeric_with_negative",
                "incomplete_or_unsupported",
            )
        )
    )
    replacement = next(
        row
        for row in range(
            book["first_data_row_number"], book["last_data_row_number"] + 1
        )
        if row not in occupied
    )
    assert replacement != original
    anomaly["complete_allzero"][0] = replacement
    project(candidate)  # Aggregate counts and the internal partition still agree.
    with pytest.raises(ValueError, match="identity or disposition changed"):
        compare_rows(report, candidate)


def test_count_preserving_flag_reassignment_is_detected(report: dict[str, Any]) -> None:
    candidate = deepcopy(report)
    book = eke(candidate)
    flags = book["anomaly_row_numbers"]["noninteger"]
    replacement = next(
        row
        for row in range(
            book["first_data_row_number"], book["last_data_row_number"] + 1
        )
        if row not in flags
    )
    flags[0] = replacement
    project(candidate)
    with pytest.raises(ValueError, match="identity or disposition changed"):
        compare_rows(report, candidate)


def test_boolean_count_and_report_identity_are_refused(
    report: dict[str, Any], tmp_path: Path
) -> None:
    report["exclusive_row_partition"]["numeric_with_negative"] = False
    with pytest.raises(ValueError, match="Invalid"):
        project(report)
    path = tmp_path / REPORT
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="identity differs"):
        retained_report(tmp_path)
