"""Preserve tied source leads without admitting shared physical sites."""

from decimal import Decimal
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import swedish_site_identity as owner

ROOT = Path(__file__).resolve().parents[4]


def test_equal_minima_are_order_independent_and_missing_points_are_unevaluated() -> (
    None
):
    point = (12.9, 56.8)
    exact = (Decimal("12.9"), Decimal("56.8"))
    sites = [
        {"sequence": name, "row": row, "point": point, "point_exact": exact}
        for row, name in [(998, "HOLK"), (1000, "KALV"), (1044, "TRAL")]
    ]
    for population in (sites, list(reversed(sites)), [sites[1], sites[2], sites[0]]):
        leads, distance, status = owner._nearest_leads(point, exact, population)
        assert [site["sequence"] for site in leads] == ["HOLK", "KALV", "TRAL"]
        assert distance == 0
        assert status == "represented_coordinate_tie"
    assert owner._nearest_leads(None, None, sites) == ([], None, "not_evaluated")
    assert owner._nearest_leads(point, exact, []) == ([], None, "not_evaluated")


def test_float_collision_does_not_claim_equal_source_coordinates() -> None:
    point = (12.9, 56.8)
    exact = (Decimal("12.9"), Decimal("56.8"))
    distinct = (Decimal("12.90000000000000000001"), Decimal("56.8"))
    sites = [
        {"sequence": "A", "row": 1, "point": point, "point_exact": exact},
        {"sequence": "B", "row": 2, "point": point, "point_exact": distinct},
    ]
    leads, distance, status = owner._nearest_leads(point, exact, sites)
    assert [site["sequence"] for site in leads] == ["A", "B"]
    assert distance == 0
    assert status == "computed_distance_ambiguous"


def test_separated_singleton_remains_a_computed_lead() -> None:
    exact = (Decimal("12"), Decimal("56"))
    sites = [
        {
            "sequence": "near",
            "row": 1,
            "point": (12.1, 56.0),
            "point_exact": (Decimal("12.1"), Decimal("56")),
        },
        {
            "sequence": "far",
            "row": 2,
            "point": (13.0, 56.0),
            "point_exact": (Decimal("13"), Decimal("56")),
        },
    ]
    leads, distance, status = owner._nearest_leads((12.0, 56.0), exact, sites)
    assert [site["sequence"] for site in leads] == ["near"]
    assert distance is not None and distance > 0
    assert status == "single_computed_lead"


def test_invalid_source_coordinates_are_refused() -> None:
    for coordinates in ([True, 56], [181, 56], [12, 91]):
        geometry = {
            "type": "Point",
            "crs": {"properties": {"name": "EPSG:4326"}},
            "coordinates": coordinates,
        }
        with pytest.raises(ValueError):
            owner.point_geometry({"geography": json.dumps(geometry)})


def test_retained_sources_keep_ties_and_refuse_transfer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workbook = ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx"
    receipt = ROOT / "data/landclim/raw/landclim_sources.json"
    projection = (
        ROOT / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json"
    )
    sites = ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json"
    rows, report = owner.compare(workbook, receipt, projection, sites)
    original = owner._published_sites
    monkeypatch.setattr(
        owner, "_published_sites", lambda *args: list(reversed(original(*args)))
    )
    reversed_rows, _ = owner.compare(workbook, receipt, projection, sites)
    assert rows == reversed_rows
    assert report["neotoma_swedish_candidate_sites"] == 77
    tied = {
        r["neotoma_site_id"]: r
        for r in rows
        if len(r["nearest_landclim_candidates"]) > 1
    }
    assert set(tied) == {
        "neotoma:site:3102",
        "neotoma:site:3435",
        "neotoma:site:28144",
        "neotoma:site:28857",
        "neotoma:site:28859",
        "neotoma:site:28874",
    }
    target = tied["neotoma:site:28857"]
    assert target["nearest_landclim_sequence"] is None
    assert target["nearest_landclim_candidates"] == ["HOLK", "KALV", "TRAL"]
    assert target["nearest_landclim_target_coincident"] is True
    assert target["same_name_sequence"] == "TRAL"
    assert all(
        row["nearest_landclim_status"] == "represented_coordinate_tie"
        for row in tied.values()
    )
    assert all(
        row["identity_decision"] == "not_established"
        and row["radius_transfer"] == "refused"
        for row in rows
    )


def test_duplicate_workbook_sequence_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from zipfile import ZipFile

    workbook = tmp_path / "landclim.xlsx"
    with ZipFile(workbook, "w"):
        pass
    receipt = tmp_path / "receipt.json"
    receipt.write_text(
        json.dumps(
            {
                "assets": [
                    {
                        "filename": workbook.name,
                        "dataset_id": "937075",
                        "sha256": owner.digest(workbook),
                    }
                ]
            }
        )
    )
    header = dict(
        zip(
            "ABCDEFHIK",
            [
                "SiteName",
                "csvfilename",
                "siteType",
                "siteradius",
                "londd",
                "latdd",
                "LCGRID_ID",
                "Country",
                "DataRestricted/NotRestriced",
            ],
            strict=True,
        )
    )
    first = {"A": "one", "B": "SAME", "E": "12", "F": "56", "I": "Sweden"}
    second = {"A": "two", "B": "SAME", "E": "13", "F": "56", "I": "Sweden"}

    coordinate_crs = "decimal degrees longitute (WGS84)"  # codespell:ignore longitute
    extra_definitions: list[tuple[int, dict[str, str]]] = []

    def fake_rows(_archive: object, member: str) -> list[tuple[int, dict[str, str]]]:
        if member.endswith("sheet1.xml"):
            return [
                (1, {"A": "siteradius", "B": "radius of the site in meters"}),
                (2, {"A": "londd", "B": coordinate_crs}),
                (3, {"A": "latdd", "B": "decimal degrees latitude (WGS84)"}),
                *extra_definitions,
            ]
        return [(1, header), (2, first), (3, second)]

    monkeypatch.setattr(owner, "sheet_rows", fake_rows)
    with pytest.raises(ValueError, match="sequence identity is duplicated"):
        owner.published_sites(workbook, receipt)
    first["E"] = "NaN"
    with pytest.raises(ValueError, match="outside geographic bounds"):
        owner.published_sites(workbook, receipt)
    first["E"] = "375"
    with pytest.raises(ValueError, match="outside geographic bounds"):
        owner.published_sites(workbook, receipt)
    first["E"] = "-12"
    second["B"] = "OTHER"
    assert owner.published_sites(workbook, receipt)[0]["point_exact"][0] == Decimal(
        "-12"
    )


def test_cli_publishes_source_bound_ties(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    output = tmp_path / "result"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "swedish_site_identity",
            "--workbook",
            str(ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx"),
            "--receipt",
            str(ROOT / "data/landclim/raw/landclim_sources.json"),
            "--projection",
            str(
                ROOT
                / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json"
            ),
            "--sites",
            str(ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json"),
            "--output",
            str(output),
        ],
    )
    assert owner.main() == 0
    report = json.loads((output / "nearest-ties.json").read_text())
    assert report["producer_sha256"] == owner.digest(Path(owner.__file__))
    assert report["candidate_sites"] == 77
    assert len(report["tied_sites"]) == 6
    assert report["same_name_tied_sites"] == 1
    same_name_tie = next(
        row
        for row in report["tied_sites"]
        if row["neotoma_site_id"] == "neotoma:site:28874"
    )
    assert [item["sequence"] for item in same_name_tie["same_name_candidates"]] == [
        "STOR",
        "STORA",
    ]
    target = next(
        row
        for row in report["tied_sites"]
        if row["neotoma_site_id"] == "neotoma:site:28857"
    )
    assert target["candidates"] == [
        {"sequence": "HOLK", "source_row": 998},
        {"sequence": "KALV", "source_row": 1000},
        {"sequence": "TRAL", "source_row": 1044},
    ]
    assert target["target_coincident"] is True
    assert target["radius_transfer"] == "refused"


def test_normalized_projection_matches_published_workbook_at_declared_precision() -> (
    None
):
    from collections import Counter
    import csv

    workbook = ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx"
    receipt = ROOT / "data/landclim/raw/landclim_sources.json"
    sites = owner.published_sites(workbook, receipt)
    expected = {f"937075:{site['sequence']}": site["point_exact"] for site in sites}
    projection = ROOT / "data/landclim/normalized/nordic_pollen_site_sequences.csv"
    with projection.open(newline="") as stream:
        selected = [
            row for row in csv.DictReader(stream) if row["record_id"] in expected
        ]
    assert Counter(row["record_id"] for row in selected) == Counter(expected.keys())
    quantum = Decimal("0.000001")
    for row in selected:
        source_point = expected[row["record_id"]]
        assert (Decimal(row["longitude"]), Decimal(row["latitude"])) == tuple(
            value.quantize(quantum) for value in source_point
        )


@pytest.mark.parametrize(
    ("distance", "field", "inside"),
    [
        (0.0099998, "same_name_within_10m", True),
        (0.0100002, "same_name_within_10m", False),
        (0.9999998, "same_name_within_1km", True),
        (1.0000002, "same_name_within_1km", False),
    ],
)
def test_report_cutoffs_use_unrounded_distances(
    monkeypatch: pytest.MonkeyPatch, distance: float, field: str, inside: bool
) -> None:
    original = owner._nearest_leads

    def controlled(
        point: tuple[float, float] | None,
        exact: tuple[Decimal, Decimal] | None,
        sites: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], float | None, str]:
        leads, value, status = original(point, exact, sites)
        return leads, distance if value is not None else None, status

    monkeypatch.setattr(owner, "_nearest_leads", controlled)
    rows, report = owner.compare(
        ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        ROOT / "data/landclim/raw/landclim_sources.json",
        ROOT / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json",
        ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json",
    )
    assert report[field] == (report["same_name_point_candidates"] if inside else 0)
    assert report["schema_version"] == "swedish-cross-source-site-comparison.v3"
    assert all(row[field] is inside for row in rows if row[field] is not None)


def test_duplicate_native_rows_must_agree_independent_of_order(tmp_path: Path) -> None:
    path = ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json"
    capture = json.loads(path.read_text())
    row = capture["rows"][0]
    capture["rows"].append(row.copy())
    target = tmp_path / "sites.json"
    args = (
        ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        ROOT / "data/landclim/raw/landclim_sources.json",
        ROOT / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json",
        target,
    )
    target.write_text(json.dumps(capture))
    expected, _ = owner.compare(*args)
    capture["rows"].reverse()
    target.write_text(json.dumps(capture))
    actual, _ = owner.compare(*args)
    assert actual == expected
    capture["rows"][0] = {
        **row,
        "source_payload": {**row["source_payload"], "sitename": "conflict"},
    }
    for population in (capture["rows"], list(reversed(capture["rows"]))):
        target.write_text(json.dumps({**capture, "rows": population}))
        with pytest.raises(ValueError, match="Conflicting native site records"):
            owner.compare(*args)


@pytest.mark.parametrize("reference", ["-1", "1", "x", "1.0"])
def test_shared_strings_refuse_invalid_indexes(tmp_path: Path, reference: str) -> None:
    from zipfile import ZipFile

    workbook = tmp_path / "book.xlsx"
    with ZipFile(workbook, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>one</t></si></sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="s"><v>{reference}</v></c></row></sheetData></worksheet>',
        )
    with ZipFile(workbook) as archive, pytest.raises(ValueError, match="shared-string"):
        owner.sheet_rows(archive, "xl/worksheets/sheet1.xml")


def test_duplicate_worksheet_cells_are_refused_even_if_empty(tmp_path: Path) -> None:
    from zipfile import ZipFile

    workbook = tmp_path / "book.xlsx"
    with ZipFile(workbook, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"/><c r="A1"><v>1</v></c></row></sheetData></worksheet>',
        )
    with (
        ZipFile(workbook) as archive,
        pytest.raises(ValueError, match="duplicate cells"),
    ):
        owner.sheet_rows(archive, "xl/worksheets/sheet1.xml")


def test_boolean_worksheet_value_is_not_a_coordinate(tmp_path: Path) -> None:
    from zipfile import ZipFile

    workbook = tmp_path / "book.xlsx"
    with ZipFile(workbook, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="E1" t="b"><v>1</v></c></row></sheetData></worksheet>',
        )
    with ZipFile(workbook) as archive, pytest.raises(ValueError, match="Boolean"):
        owner.sheet_rows(archive, "xl/worksheets/sheet1.xml")


def test_symmetric_nearest_leads_are_not_lost_to_float_rounding() -> None:
    exact = (Decimal("15"), Decimal("0"))
    sites = [
        {
            "sequence": "east",
            "row": 1,
            "point": (15.1, 0.0),
            "point_exact": (Decimal("15.1"), Decimal("0")),
        },
        {
            "sequence": "west",
            "row": 2,
            "point": (14.9, 0.0),
            "point_exact": (Decimal("14.9"), Decimal("0")),
        },
    ]
    leads, _, status = owner._nearest_leads((15.0, 0.0), exact, sites)
    assert [site["sequence"] for site in leads] == ["east", "west"]
    assert status == "computed_distance_ambiguous"


def test_duplicate_worksheet_row_cannot_hide_duplicate_cells(tmp_path: Path) -> None:
    from zipfile import ZipFile

    workbook = tmp_path / "book.xlsx"
    with ZipFile(workbook, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><v>1</v></c></row><row r="1"><c r="A1"><v>2</v></c></row></sheetData></worksheet>',
        )
    with ZipFile(workbook) as archive, pytest.raises(ValueError, match="duplicate row"):
        owner.sheet_rows(archive, "xl/worksheets/sheet1.xml")


def test_cell_reference_must_belong_to_its_enclosing_row(tmp_path: Path) -> None:
    from zipfile import ZipFile

    workbook = tmp_path / "book.xlsx"
    with ZipFile(workbook, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><v>1</v></c></row><row r="2"><c r="A1"><v>2</v></c></row></sheetData></worksheet>',
        )
    with (
        ZipFile(workbook) as archive,
        pytest.raises(ValueError, match="does not match its row"),
    ):
        owner.sheet_rows(archive, "xl/worksheets/sheet1.xml")


def test_near_antipodal_symmetric_leads_are_numerically_ambiguous() -> None:
    exact = (Decimal("15"), Decimal("60"))
    sites = [
        {
            "sequence": "south",
            "row": 1,
            "point": (-165.0, -60.0001),
            "point_exact": (Decimal("-165"), Decimal("-60.0001")),
        },
        {
            "sequence": "north",
            "row": 2,
            "point": (-165.0, -59.9999),
            "point_exact": (Decimal("-165"), Decimal("-59.9999")),
        },
    ]
    leads, _, status = owner._nearest_leads((15.0, 60.0), exact, sites)
    assert [site["sequence"] for site in leads] == ["north", "south"]
    assert status == "computed_distance_ambiguous"


@pytest.mark.parametrize("values", [(0, False), (False, 0), (1, 1.0), (1.0, 1)])
def test_duplicate_owner_preserves_json_value_types(
    tmp_path: Path, values: tuple[object, object]
) -> None:
    path = ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json"
    capture = json.loads(path.read_text())
    row = capture["rows"][0]
    capture["rows"] = [
        item for item in capture["rows"] if item["site_id"] != row["site_id"]
    ]
    for value in values:
        capture["rows"].append(
            {**row, "source_payload": {**row["source_payload"], "altitude": value}}
        )
    sites = tmp_path / "sites.json"
    sites.write_text(json.dumps(capture))
    with pytest.raises(ValueError, match="Conflicting native site records"):
        owner.compare(
            ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
            ROOT / "data/landclim/raw/landclim_sources.json",
            ROOT
            / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json",
            sites,
        )


@pytest.mark.parametrize("native", [None, True, "13336", 999])
def test_real_comparison_requires_the_selected_native_site(
    tmp_path: Path, native: object
) -> None:
    sites = ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json"
    capture = json.loads(sites.read_bytes())
    target = next(
        row for row in capture["rows"] if row["site_id"] == "neotoma:site:13336"
    )
    if native is None:
        del target["source_payload"]["siteid"]
    else:
        target["source_payload"]["siteid"] = native
    changed = tmp_path / "sites.json"
    changed.write_text(json.dumps(capture))
    with pytest.raises(ValueError, match="wrapper and native identity differ"):
        owner.compare(
            ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
            ROOT / "data/landclim/raw/landclim_sources.json",
            ROOT
            / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json",
            changed,
        )


@pytest.mark.parametrize("reverse", [False, True])
def test_both_orders_refuse_competing_workbook_receipts(
    tmp_path: Path, reverse: bool
) -> None:
    raw = ROOT / "data/landclim/raw"
    receipt = json.loads((raw / "landclim_sources.json").read_bytes())
    name = "landclim_ii_site_metadata.xlsx"
    asset = next(row for row in receipt["assets"] if row["filename"] == name)
    receipt["assets"].append({**asset, "sha256": "0" * 64})
    if reverse:
        receipt["assets"].reverse()
    changed = tmp_path / "receipt.json"
    changed.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="one matching receipt member"):
        owner.published_sites(raw / name, changed)


@pytest.mark.parametrize(
    "geometry",
    [
        '{"type":"Point","coordinates":[12,52],"coordinates":[11,51],'
        '"crs":{"properties":{"name":"EPSG:4326"}}}',
        '{"type":"Point","coordinates":[12,52],'
        '"crs":{"properties":{"name":"different","name":"EPSG:4326"}}}',
    ],
)
def test_exact_point_refuses_ambiguous_json(geometry: str) -> None:
    with pytest.raises(ValueError, match="duplicate members"):
        owner.exact_point_geometry({"geography": geometry})


def test_comparison_uses_the_same_captured_bytes_for_parsing_and_digests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paths = (
        ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        ROOT / "data/landclim/raw/landclim_sources.json",
        ROOT / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json",
        ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json",
    )
    read_bytes = Path.read_bytes
    original = {path: read_bytes(path) for path in paths}
    seen: set[Path] = set()

    def read_once(path: Path) -> bytes:
        if path in seen:
            return b"replacement"
        seen.add(path)
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read_once)
    _, report = owner.compare(*paths)
    assert seen == set(paths)
    assert report["landclim_swedish_sequences"] == 84
    assert report["identity_admitted"] == 0
    for key, path in zip(
        (
            "landclim_workbook_sha256",
            "landclim_receipt_sha256",
            "neotoma_projection_sha256",
            "neotoma_sites_part_sha256",
        ),
        paths,
        strict=True,
    ):
        assert report[key] == hashlib.sha256(original[path]).hexdigest()


@pytest.mark.parametrize("outer", ["sites", "projection"])
@pytest.mark.parametrize("reverse", [False, True])
def test_comparison_refuses_ambiguous_outer_site_identity(
    monkeypatch: pytest.MonkeyPatch, outer: str, reverse: bool
) -> None:
    paths = (
        ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        ROOT / "data/landclim/raw/landclim_sources.json",
        ROOT / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json",
        ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json",
    )
    original_read = Path.read_bytes
    target = paths[3] if outer == "sites" else paths[2]
    content = original_read(target)
    if outer == "sites":
        original = b'"siteid": 13336'
        conflicting = b'"siteid": 999'
        assert content.count(original) == 1
        replacement = b", ".join(
            (original, conflicting) if reverse else (conflicting, original)
        )
        altered = content.replace(original, replacement, 1)
    else:
        document = json.loads(content)
        row = next(
            item
            for item in document["basin_rows"]
            if item["site_id"] == "neotoma:site:13336"
        )
        encoded = json.dumps(document, ensure_ascii=False).encode()
        row_bytes = json.dumps(row, ensure_ascii=False).encode()
        original = b'"site_id": "neotoma:site:13336"'
        conflicting = b'"site_id": "neotoma:site:999"'
        assert encoded.count(row_bytes) == row_bytes.count(original) == 1
        replacement = b", ".join(
            (original, conflicting) if reverse else (conflicting, original)
        )
        altered = encoded.replace(
            row_bytes, row_bytes.replace(original, replacement, 1), 1
        )

    def read_bytes(path: Path) -> bytes:
        return altered if path == target else original_read(path)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    with pytest.raises(ValueError, match="duplicate members"):
        owner.compare(*paths)
