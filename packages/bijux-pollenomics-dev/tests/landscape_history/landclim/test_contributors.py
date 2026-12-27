"""Controls for sequence availability and independently supported membership."""

import csv
from io import StringIO

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.contributors.records import (
    Sequence,
    build_rows,
)


def input_rows() -> bytes:
    fields = [
        "grid_id",
        "younger_bp",
        "older_bp",
        "quality",
        "status",
        "source_OL",
        "source_AL",
    ]
    out = StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fields)
    writer.writeheader()
    for younger, older in [(0, 100), (100, 350), (350, 700), (700, 1200)]:
        writer.writerow(
            {
                "grid_id": "1",
                "younger_bp": younger,
                "older_bp": older,
                "quality": "high",
                "status": "eligible",
                "source_OL": "12",
                "source_AL": "3",
            }
        )
    return out.getvalue().encode()


def fixture_sequences() -> tuple[Sequence, ...]:
    return (
        Sequence(
            "a",
            "first",
            "Sweden",
            "1",
            "2",
            {"0-100": "L", "100-350": "-", "350-700": "B", "700-1200": "-"},
        ),
        Sequence(
            "b",
            "second",
            "Norway",
            "1",
            "1",
            {"0-100": "-", "100-350": "B", "350-700": "-", "700-1200": "B"},
        ),
    )


def test_flags_do_not_authenticate_membership_and_two_pairs_are_retained():
    rows = build_rows(input_rows(), fixture_sequences())
    assert len(rows) == 4
    assert all(
        row["confirmed"] == [] and row["confirmed_membership_changed"] is None
        for row in rows
    )
    assert all(set(row["changed_source_availability"]) == {"a", "b"} for row in rows)
    assert all(
        row["conditional_minimum"] == 0 and row["conditional_maximum"] == 2
        for row in rows
    )
    assert rows[0]["candidate"] == ["a"] and rows[0]["unknown"] == ["b"]
    assert rows[0]["workbook_roster"][1]["country"] == "Norway"


def test_attested_changed_and_unchanged_memberships():
    known = {
        ("1", "0-100"): frozenset({"a"}),
        ("1", "100-350"): frozenset({"b"}),
        ("1", "350-700"): frozenset({"a"}),
        ("1", "700-1200"): frozenset({"a"}),
    }
    rows = build_rows(input_rows(), fixture_sequences(), known)
    assert [r["confirmed_membership_changed"] for r in rows] == [
        True,
        True,
        False,
        False,
    ]
    assert rows[0]["warning"] == "confirmed_membership_changed"


def test_foreign_or_duplicate_identities_refuse():
    with pytest.raises(ValueError, match="outside"):
        build_rows(
            input_rows(), fixture_sequences(), {("1", "0-100"): frozenset({"foreign"})}
        )
    with pytest.raises(ValueError, match="Duplicate workbook"):
        build_rows(input_rows(), fixture_sequences() * 2)
