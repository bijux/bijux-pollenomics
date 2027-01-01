"""Exercise the country publisher's workbook occurrence and owner boundaries."""

from __future__ import annotations

import csv
from decimal import Decimal, localcontext
from io import BytesIO
from pathlib import Path
import warnings
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.source_completion.hyde_country_cropland import (
    COUNTRIES,
    TABLE,
    YEARS,
    _country_codes,
    _table,
    publish,
)
from bijux_pollenomics_dev.source_completion.hyde_country_grid_conservation import (
    HEADER,
    ISO_MEMBER,
    _crop_totals,
    _iso_positions,
)
from bijux_pollenomics_dev.source_completion.hyde_decimal import (
    ExactAreaSum,
    parse_area,
)

_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"
_WORKSHEET = f"{_REL}/worksheet"
_SHARED_STRINGS = f"{_REL}/sharedStrings"


def _zip(entries: list[tuple[str, bytes]]) -> bytes:
    output = BytesIO()
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Duplicate name:")
        with ZipFile(output, "w") as archive:
            for name, data in entries:
                archive.writestr(name, data)
    return output.getvalue()


def _sheet(
    *,
    duplicate: tuple[str, str] | None = None,
    scenario: str = "base",
    land_class: str = "cropland",
    denmark_code: str = "208",
) -> bytes:
    rows = []
    for row_id, iso, name in (
        (2, denmark_code, 0),
        (9, "246", 1),
        (20, "578", 2),
        (44, "752", 3),
    ):
        first = f'<c r="A{row_id}"><v>{iso}</v></c>'
        if row_id == 2 and duplicate is not None:
            first = "".join(f'<c r="A2"><v>{value}</v></c>' for value in duplicate)
        rows.append(
            f'<row r="{row_id}">{first}<c r="B{row_id}" t="s"><v>{name}</v></c></row>'
        )
    # Extra columns show that equal country codes do not select among distinct sheets.
    rows.append(
        f'<row r="50"><c r="C50" t="inlineStr"><is><t>{scenario}</t></is></c><c r="D50" t="inlineStr"><is><t>{land_class}</t></is></c><c r="E50"><v>100</v></c></row>'
    )
    return f'<worksheet xmlns="{_MAIN}"><sheetData>{"".join(rows)}</sheetData></worksheet>'.encode()


def _workbook(
    *,
    extra_sheets: list[tuple[str, bytes]] | None = None,
    duplicate: tuple[str, str] | None = None,
    wrong_denmark: bool = False,
    duplicate_member: str | None = None,
    reversed_members: bool = False,
    primary_sheet: tuple[str, bytes] | None = None,
) -> bytes:
    names = ["Denmark", "Finland", "Norway", "Sweden"]
    strings = (
        f'<sst xmlns="{_MAIN}">'
        + "".join(f"<si><t>{name}</t></si>" for name in names)
        + "</sst>"
    ).encode()
    sheets = [
        primary_sheet
        or (
            "country",
            _sheet(duplicate=duplicate, denmark_code="999" if wrong_denmark else "208"),
        ),
        *(extra_sheets or []),
    ]
    sheet_nodes = "".join(
        f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>'
        for i, (name, _) in enumerate(sheets, 1)
    )
    workbook = f'<workbook xmlns="{_MAIN}" xmlns:r="{_REL}"><sheets>{sheet_nodes}</sheets></workbook>'.encode()
    rel_nodes = "".join(
        f'<Relationship Id="rId{i}" Type="{_WORKSHEET}" Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, len(sheets) + 1)
    )
    rel_nodes += f'<Relationship Id="rIdStrings" Type="{_SHARED_STRINGS}" Target="sharedStrings.xml"/>'
    relationships = (
        f'<Relationships xmlns="{_PACKAGE}">{rel_nodes}</Relationships>'.encode()
    )
    entries = [
        ("xl/workbook.xml", workbook),
        ("xl/_rels/workbook.xml.rels", relationships),
        ("xl/sharedStrings.xml", strings),
    ]
    entries.extend(
        (f"xl/worksheets/sheet{i}.xml", data) for i, (_, data) in enumerate(sheets, 1)
    )
    if duplicate_member:
        original = next(data for name, data in entries if name == duplicate_member)
        conflict = (duplicate_member, b"<conflicting/>")
        index = next(
            i for i, (name, _) in enumerate(entries) if name == duplicate_member
        )
        if reversed_members:
            entries[index] = conflict
            entries.append((duplicate_member, original))
        else:
            entries.append(conflict)
    return _zip(entries)


def _outer(workbook: bytes) -> bytes:
    return _zip([("HYDE_country_codes.xlsx", workbook)])


def test_sparse_country_worksheet_and_wrong_code() -> None:
    assert _country_codes(_outer(_workbook())) == {
        "DK": "208",
        "FI": "246",
        "NO": "578",
        "SE": "752",
    }
    with pytest.raises(ValueError, match="country code mapping changed"):
        _country_codes(_outer(_workbook(wrong_denmark=True)))


@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_outer_workbook_refuses_both_orders(reverse: bool) -> None:
    valid = _workbook()
    entries = [
        ("HYDE_country_codes.xlsx", valid),
        ("HYDE_country_codes.xlsx", b"conflict"),
    ]
    with pytest.raises(ValueError, match="member occurrence is ambiguous"):
        _country_codes(_zip(entries[::-1] if reverse else entries))


@pytest.mark.parametrize(
    "name",
    [
        "xl/sharedStrings.xml",
        "xl/worksheets/sheet1.xml",
        "xl/workbook.xml",
        "xl/_rels/workbook.xml.rels",
    ],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_consumed_workbook_member_refuses_both_orders(
    name: str, reverse: bool
) -> None:
    with pytest.raises(ValueError, match="member occurrence is ambiguous"):
        _country_codes(
            _outer(_workbook(duplicate_member=name, reversed_members=reverse))
        )


@pytest.mark.parametrize("values", [("208", "999"), ("999", "208")])
def test_repeated_cell_refuses_both_occurrence_orders(values: tuple[str, str]) -> None:
    with pytest.raises(ValueError, match="cell ownership is ambiguous"):
        _country_codes(_outer(_workbook(duplicate=values)))


@pytest.mark.parametrize("reverse", [False, True])
def test_equal_totals_do_not_select_between_conflicting_candidate_worksheets(
    reverse: bool,
) -> None:
    # Both sheets carry the same country mapping and total, but different source labels.
    first = _sheet(scenario="base", land_class="cropland")
    second = _sheet(scenario="lower", land_class="forest")
    alternatives = [("country", first), ("COUNTRY", second)]
    if reverse:
        alternatives.reverse()
    workbook = _workbook(primary_sheet=alternatives[0], extra_sheets=[alternatives[1]])
    with pytest.raises(ValueError, match="worksheet names are ambiguous"):
        _country_codes(_outer(workbook))


def _source_root(root: Path, archive: bytes) -> Path:
    original = root / "original"
    original.mkdir(parents=True)
    (original / "general_files.zip").write_bytes(archive)
    table = "region 500 1000 1500 1700 1900 2000 2025\n" + "".join(
        f"{code} 1 1 1 1 1 1 1\n" for code in ("208", "246", "578", "752")
    )
    for scenario in ("base", "lower", "upper"):
        path = original / f"gbc2025_7apr_{scenario}" / "txt" / "cropland_c.txt"
        path.parent.mkdir(parents=True)
        path.write_text(table, encoding="utf-8")
    return root


def test_public_publisher_refuses_duplicate_workbook_before_creating_output(
    tmp_path: Path,
) -> None:
    workbook = _workbook()
    duplicate = _zip(
        [
            ("HYDE_country_codes.xlsx", b"conflict"),
            ("HYDE_country_codes.xlsx", workbook),
        ]
    )
    source = _source_root(tmp_path / "source", duplicate)
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="member occurrence is ambiguous"):
        publish(source, output)
    assert not output.exists()


def test_public_publisher_accepts_one_source_qualified_country_sheet(
    tmp_path: Path,
) -> None:
    workbook = _workbook(extra_sheets=[("regions", _sheet())])
    source = _source_root(tmp_path / "source", _outer(workbook))
    output = tmp_path / "output"
    report = publish(source, output)
    assert report["rows"] == 84
    assert len((output / "country-years.csv").read_text().splitlines()) == 85


def _rewrite_member(workbook: bytes, name: str, replace) -> bytes:  # type: ignore[no-untyped-def]
    with ZipFile(BytesIO(workbook)) as archive:
        return _zip(
            [
                (
                    info.filename,
                    replace(archive.read(info))
                    if info.filename == name
                    else archive.read(info),
                )
                for info in archive.infolist()
            ]
        )


def test_declared_string_part_wins_over_decoy() -> None:
    workbook = _workbook()
    with ZipFile(BytesIO(workbook)) as archive:
        original = archive.read("xl/sharedStrings.xml")
        entries = []
        for info in archive.infolist():
            raw = archive.read(info)
            if info.filename == "xl/_rels/workbook.xml.rels":
                raw = raw.replace(
                    b'Target="sharedStrings.xml"', b'Target="alternate/strings.xml"'
                )
            elif info.filename == "xl/sharedStrings.xml":
                raw = b"<decoy/>"
            entries.append((info.filename, raw))
        entries.append(("xl/alternate/strings.xml", original))
    assert _country_codes(_outer(_zip(entries)))["DK"] == "208"


def test_reordered_country_and_regions_sheets_follow_the_relationship() -> None:
    workbook = _workbook(
        primary_sheet=("regions", _sheet()), extra_sheets=[("country", _sheet())]
    )
    assert _country_codes(_outer(workbook))["DK"] == "208"


@pytest.mark.parametrize("values", [("208", "999"), ("999", "208")])
def test_contradictory_values_in_one_cell_refuse(values: tuple[str, str]) -> None:
    workbook = _rewrite_member(
        _workbook(),
        "xl/worksheets/sheet1.xml",
        lambda data: data.replace(
            b"<v>208</v>", f"<v>{values[0]}</v><v>{values[1]}</v>".encode(), 1
        ),
    )
    with pytest.raises(ValueError, match="cell values are ambiguous"):
        _country_codes(_outer(workbook))


@pytest.mark.parametrize("index", ["-4", "", "00", "+0", "999"])
def test_invalid_shared_string_index_refuses(index: str) -> None:
    workbook = _rewrite_member(
        _workbook(),
        "xl/worksheets/sheet1.xml",
        lambda data: data.replace(
            b'<c r="B2" t="s"><v>0</v></c>',
            f'<c r="B2" t="s"><v>{index}</v></c>'.encode(),
            1,
        ),
    )
    with pytest.raises(
        ValueError, match="cell value is empty|shared-string index is invalid"
    ):
        _country_codes(_outer(workbook))


def test_multiple_worksheet_data_containers_refuse() -> None:
    workbook = _rewrite_member(
        _workbook(),
        "xl/worksheets/sheet1.xml",
        lambda data: data.replace(
            b'</row><row r="9">', b'</row></sheetData><sheetData><row r="9">', 1
        ),
    )
    with pytest.raises(ValueError, match="worksheet data is ambiguous"):
        _country_codes(_outer(workbook))


@pytest.mark.parametrize(
    "mutation", ["traversal", "external", "missing", "duplicate", "duplicate-strings"]
)
def test_public_publisher_refuses_unsafe_or_ambiguous_relationships(
    tmp_path: Path,
    mutation: str,
) -> None:
    def mutate(raw: bytes) -> bytes:
        worksheet = f'<Relationship Id="rId1" Type="{_WORKSHEET}" Target="worksheets/sheet1.xml"/>'.encode()
        strings = f'<Relationship Id="rIdStrings" Type="{_SHARED_STRINGS}" Target="sharedStrings.xml"/>'.encode()
        if mutation == "traversal":
            return raw.replace(
                b'Target="worksheets/sheet1.xml"', b'Target="../other.xml"'
            )
        if mutation == "external":
            return raw.replace(
                b'Target="worksheets/sheet1.xml"',
                b'Target="worksheets/sheet1.xml" TargetMode="External"',
            )
        if mutation == "missing":
            return raw.replace(worksheet, b"")
        if mutation == "duplicate":
            return raw.replace(worksheet, worksheet + worksheet)
        return raw.replace(
            strings, strings + strings.replace(b"rIdStrings", b"rIdStrings2")
        )

    workbook = _rewrite_member(_workbook(), "xl/_rels/workbook.xml.rels", mutate)
    source = _source_root(tmp_path / "source", _outer(workbook))
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="relationship"):
        publish(source, output)
    assert not output.exists()


@pytest.mark.parametrize(
    ("original", "replacement", "message"),
    [
        (
            b'<c r="A2"><v>208</v></c>',
            b'<c r="A2" t="e"><v>208</v></c>',
            "cell type is unsupported",
        ),
        (
            b'<c r="B2" t="s"><v>0</v></c>',
            b'<c r="B2" t="n"><v>Denmark</v></c>',
            "numeric cell is invalid",
        ),
    ],
)
def test_wrong_native_cell_type_refuses_country_identity(
    original: bytes,
    replacement: bytes,
    message: str,
) -> None:
    workbook = _rewrite_member(
        _workbook(),
        "xl/worksheets/sheet1.xml",
        lambda data: data.replace(original, replacement, 1),
    )
    with pytest.raises(ValueError, match=message):
        _country_codes(_outer(workbook))


@pytest.mark.parametrize(
    "target",
    ["worksheets/sheet1.xml", "worksheets//sheet1.xml", "worksheets/%73heet1.xml"],
)
def test_public_publisher_refuses_a_shared_or_aliased_country_worksheet(
    tmp_path: Path,
    target: str,
) -> None:
    workbook = _workbook(extra_sheets=[("other", _sheet())])
    workbook = _rewrite_member(
        workbook,
        "xl/_rels/workbook.xml.rels",
        lambda raw: raw.replace(
            b'Target="worksheets/sheet2.xml"', f'Target="{target}"'.encode()
        ),
    )
    source = _source_root(tmp_path / "source", _outer(workbook))
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="worksheet|relationship"):
        publish(source, output)
    assert not output.exists()


def test_unrelated_chart_sheet_does_not_claim_country_worksheet() -> None:
    workbook = _workbook(extra_sheets=[("chart", _sheet())])
    workbook = _rewrite_member(
        workbook,
        "xl/_rels/workbook.xml.rels",
        lambda raw: raw.replace(
            f'Type="{_WORKSHEET}" Target="worksheets/sheet2.xml"'.encode(),
            f'Type="{_REL}/chartsheet" Target="chartsheets/sheet1.xml"'.encode(),
        ),
    )
    with ZipFile(BytesIO(workbook)) as archive:
        entries = [(info.filename, archive.read(info)) for info in archive.infolist()]
    entries.append(
        ("xl/chartsheets/sheet1.xml", f'<chartsheet xmlns="{_MAIN}"/>'.encode())
    )
    assert _country_codes(_outer(_zip(entries)))["DK"] == "208"


def test_public_publisher_refuses_chart_relationship_to_country_part(
    tmp_path: Path,
) -> None:
    workbook = _workbook(extra_sheets=[("chart", _sheet())])
    workbook = _rewrite_member(
        workbook,
        "xl/_rels/workbook.xml.rels",
        lambda raw: raw.replace(
            f'Type="{_WORKSHEET}" Target="worksheets/sheet2.xml"'.encode(),
            f'Type="{_REL}/chartsheet" Target="worksheets/sheet1.xml"'.encode(),
        ),
    )
    source = _source_root(tmp_path / "source", _outer(workbook))
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="multiple sheet owners"):
        publish(source, output)
    assert not output.exists()


@pytest.mark.parametrize("precision", [2, 6, 28])
def test_country_publisher_preserves_signed_near_cancellation(
    tmp_path: Path, precision: int
) -> None:
    source = _source_root(tmp_path / "source", _outer(_workbook()))
    for scenario, value in (
        ("base", "12345.12345678901234567890"),
        ("lower", "12345.12345678901234567889"),
        ("upper", "12345.12345678901234567891"),
    ):
        table = source / TABLE.format(scenario=scenario)
        header, *country_rows = table.read_text().splitlines()
        table.write_text(
            "\n".join(
                [header, *(row.replace(" 1", f" {value}") for row in country_rows)]
            )
            + "\n"
        )
    with localcontext(prec=precision):
        result = publish(source, tmp_path / "product")
    assert result["rows"] == 84
    with (tmp_path / "product/country-years.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert {
        row["difference_from_base_km2"] for row in rows if row["scenario"] == "lower"
    } == {"-1E-20"}
    assert {
        row["difference_from_base_km2"] for row in rows if row["scenario"] == "upper"
    } == {"1E-20"}


def test_grid_accumulation_preserves_small_areas_and_native_zero_count() -> None:
    tokens = ["1", "1e-28", "0.000"] + ["-9999"] * 4317
    body = "\n".join(" ".join(pair) for pair in HEADER)
    archive = _zip([("crop.asc", (body + "\n" + " ".join(tokens) + "\n").encode())])
    with localcontext(prec=2):
        totals, rows, zeros = _crop_totals(archive, [{"DK": [0, 1, 2]}], "crop.asc")
    assert totals["DK"] == Decimal("1.0000000000000000000000000001")
    assert rows["DK"] == 3 and zeros["DK"] == 1
    assert rows["SE"] == 0 and zeros["SE"] == 0


def test_bounded_decimal_accumulator_handles_large_finite_population() -> None:
    total = ExactAreaSum()
    with localcontext(prec=2):
        large = parse_area("1e120")
        small = parse_area("1e-180")
        for _ in range(50_000):
            total.add(large)
            total.add(small)
        assert total.value() == Decimal("5" + "0" * 299 + "5" + "0" * 4 + "e-180")


@pytest.mark.parametrize(
    "token", ["NaN", "sNaN", "Infinity", "-0.01", "1e-1025", "1" * 257, "1__2"]
)
def test_grid_refuses_invalid_or_excessive_selected_values(token: str) -> None:
    body = "\n".join(" ".join(pair) for pair in HEADER)
    archive = _zip(
        [("crop.asc", (body + "\n" + " ".join([token] + ["0"] * 4319) + "\n").encode())]
    )
    with pytest.raises(ValueError, match="HYDE"):
        _crop_totals(archive, [{"DK": [0]}], "crop.asc")


def test_country_table_refuses_underscore_separators() -> None:
    header = "region " + " ".join(map(str, YEARS))
    codes = {country: iso for country, (_, iso) in COUNTRIES.items()}
    rows = [f"{iso} " + " ".join(["1__2"] * len(YEARS)) for iso in codes.values()]
    with pytest.raises(ValueError, match="HYDE"):
        _table((header + "\n" + "\n".join(rows)).encode(), codes)


def _iso_grid(first_row: list[bytes]) -> bytes:
    header = b"".join(" ".join(pair).encode() + b"\n" for pair in HEADER)
    other_row = b" ".join([b"-9999"] * 4320) + b"\n"
    body = b" ".join(first_row + [b"-9999"] * (4320 - len(first_row))) + b"\n"
    return _zip([(ISO_MEMBER, header + body + other_row * 2159)])


@pytest.mark.parametrize(
    "token", [b"208.0", b"0208", b"+208", b"2e2", b"0", b"???", b"\xff"]
)
def test_iso_grid_refuses_unsupported_tokens_before_country_selection(
    token: bytes,
) -> None:
    archive = _iso_grid([b"208", b"246", b"578", b"752", token])
    with pytest.raises(
        ValueError, match="ISO grid row 1 has an unsupported country token"
    ):
        _iso_positions(archive, {"DK": "208", "FI": "246", "NO": "578", "SE": "752"})


def test_iso_grid_preserves_nodata_and_other_country_outside_the_selected_mask() -> (
    None
):
    archive = _iso_grid([b"208", b"246", b"578", b"-9999", b"752", b"4", b"208"])
    positions, counts = _iso_positions(
        archive, {"DK": "208", "FI": "246", "NO": "578", "SE": "752"}
    )
    assert len(positions) == 2160
    assert positions[0] == {"DK": [0, 6], "FI": [1], "NO": [2], "SE": [4]}
    assert not any(positions[1:])
    assert counts == {"DK": 2, "FI": 1, "NO": 1, "SE": 1}
