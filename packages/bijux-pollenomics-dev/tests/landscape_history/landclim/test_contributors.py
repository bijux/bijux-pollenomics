"""Controls for sequence availability and independently supported membership."""

import csv
from io import StringIO

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.contributors.records import (
    Membership,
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


def test_flags_do_not_authenticate_membership_and_two_pairs_are_retained() -> None:
    rows = build_rows(input_rows(), fixture_sequences())
    assert len(rows) == 4
    assert all(
        row["confirmed"] == [] and row["confirmed_membership_changed"] is None
        for row in rows
    )
    assert all(set(row["source_flag_changes"]) == {"a", "b"} for row in rows)
    assert all(
        row["conditional_minimum"] == 0 and row["conditional_maximum"] == 2
        for row in rows
    )
    assert rows[0]["candidate"] == ["a"] and rows[0]["unknown"] == ["b"]
    assert rows[0]["workbook_roster"][1]["country"] == "Norway"


def test_attested_changed_and_unchanged_memberships() -> None:
    known = {
        ("1", "0-100"): Membership(frozenset({"a"}), True),
        ("1", "100-350"): Membership(frozenset({"b"}), True),
        ("1", "350-700"): Membership(frozenset({"a"}), True),
        ("1", "700-1200"): Membership(frozenset({"a"}), True),
    }
    rows = build_rows(input_rows(), fixture_sequences(), known)
    assert [r["confirmed_membership_changed"] for r in rows] == [
        True,
        True,
        False,
        False,
    ]
    assert rows[0]["warning"] == "confirmed_membership_changed"


def test_foreign_or_duplicate_identities_refuse() -> None:
    with pytest.raises(ValueError, match="outside"):
        build_rows(
            input_rows(),
            fixture_sequences(),
            {("1", "0-100"): Membership(frozenset({"foreign"}), True)},
        )
    with pytest.raises(ValueError, match="Duplicate workbook"):
        build_rows(input_rows(), fixture_sequences() * 2)


def test_bog_lake_label_conflict_is_not_availability_marking_change() -> None:
    s = Sequence(
        "c",
        "third",
        "Sweden",
        "1",
        "2",
        {"0-100": "B", "100-350": "L", "350-700": "B", "700-1200": "B"},
    )
    rows = build_rows(input_rows(), (s,))
    assert rows[0]["source_label_conflicts"] == ["c"]
    assert rows[0]["source_flag_marking_changes"] == []
    assert rows[0]["confirmed_membership_changed"] is None


@pytest.mark.parametrize(
    "old,new",
    [
        (b"eligible,12,3", b"no_data,0,0"),
        (b"eligible,12,3", b"eligible,NaN,3"),
        (b"eligible,12,3", b"eligible,,3"),
    ],
)
def test_inconsistent_grid_values_refuse(old: bytes, new: bytes) -> None:
    with pytest.raises(ValueError):
        build_rows(input_rows().replace(old, new, 1), fixture_sequences())


def test_partial_membership_does_not_establish_change() -> None:
    known = {
        ("1", "0-100"): Membership(frozenset({"a"}), False),
        ("1", "100-350"): Membership(frozenset({"b"}), False),
    }
    rows = build_rows(input_rows(), fixture_sequences(), known)
    assert rows[0]["confirmed_membership_changed"] is None
    assert rows[0]["conditional_minimum"] == 1
    assert rows[0]["conditional_maximum"] == 2


@pytest.mark.parametrize("column", ["I", "M", "T"])
def test_workbook_header_schema_refuses_mislabelled_fields(
    monkeypatch: pytest.MonkeyPatch, column: str
) -> None:
    from bijux_pollenomics.reporting.modeled_context.contracts import (
        PANGAEA_WINDOWS_PRESENT_TO_OLDEST,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.contributors import records

    columns = ["S", "T", "U", "V", "W", "X", "Y", "Z"] + [
        f"A{chr(65 + i)}" for i in range(17)
    ]
    header = {
        "A": "SiteName",
        "B": "csvfilename",
        "H": "LCGRID_ID",
        "I": "Country",
        "M": "nTWs",
    }
    header.update(
        {
            col: f"{y}-{o}"
            for col, (_, y, o) in zip(
                columns, PANGAEA_WINDOWS_PRESENT_TO_OLDEST, strict=True
            )
        }
    )
    header[column] = "unrecognized"
    monkeypatch.setattr(records, "native_sheet", lambda *_: ((1, header, {}),))
    with pytest.raises(ValueError):
        records.workbook_sequences(b"unused")


def test_retained_workbook_bog_lake_conflict_stays_unresolved() -> None:
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.contributors.records import (
        workbook_sequences,
    )

    workbook = Path("data/landclim/raw/landclim_ii_site_metadata.xlsx").read_bytes()
    dispositions = Path(
        "reports/science/swedish-landscape-history/cell-dispositions.csv"
    ).read_bytes()
    rows = build_rows(dispositions, workbook_sequences(workbook))
    row = next(r for r in rows if r["grid_id"] == "832" and r["younger_bp"] == 0)
    identifier = "937075:landclim_ii_site_metadata.xlsx#LANDCLIMII metadata file!1041"
    assert identifier in row["source_label_conflicts"]
    assert identifier not in row["source_flag_marking_changes"]
    assert row["confirmed_membership_changed"] is None


def test_retained_window_totals_do_not_override_flags() -> None:
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.contributors.records import (
        workbook_sequences,
    )

    rows = build_rows(
        Path(
            "reports/science/swedish-landscape-history/cell-dispositions.csv"
        ).read_bytes(),
        workbook_sequences(
            Path("data/landclim/raw/landclim_ii_site_metadata.xlsx").read_bytes()
        ),
    )
    for grid, name, declared, marked in (
        ("829", "EXHU", "8", 16),
        ("880", "ROGB", "5", 13),
    ):
        row = next(r for r in rows if r["grid_id"] == grid and r["younger_bp"] == 0)
        source = next(s for s in row["workbook_roster"] if s["sequence"] == name)
        assert (
            source["reported_window_total"],
            source["marked_windows"],
            source["reported_window_total_conflict"],
        ) == (declared, marked, True)
        assert row["confirmed_membership_changed"] is None
