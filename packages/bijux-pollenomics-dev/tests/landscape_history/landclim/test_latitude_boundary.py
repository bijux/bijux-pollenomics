"""Check boundary translations on fixed, full-cell source support."""

from bijux_pollenomics_dev.landscape_history.landclim.classification import TAXA
from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS, CellWindow
from bijux_pollenomics_dev.landscape_history.landclim.latitude_boundary import (
    sensitivity,
)


def _cell(
    grid: str, latitude: float, window: tuple[int, int], changed: bool
) -> CellWindow:
    values = dict.fromkeys(TAXA, 0.0)
    values["Pinus"] = 0.0 if changed else 100.0
    values["Betula"] = 100.0 if changed else 0.0
    values["AL"] = values["OL"] = 0.0
    return CellWindow(grid, 15.5, latitude, *window, "high", values, {}, "eligible", "")


def test_half_open_edges_cross_and_quarter_shift_does_not() -> None:
    cells = tuple(
        _cell(grid, latitude, window, grid == "south" and window == WINDOWS[0])
        for grid, latitude in [("south", 57.5), ("inside", 60.5), ("north", 61.5)]
        for window in WINDOWS[:8]
    )
    rows = {row["shift_degrees"]: row for row in sensitivity(cells)}
    assert rows[0.0]["grid_ids"] == ["inside"]
    assert rows[-0.25]["grid_ids"] == ["inside"]
    assert rows[0.25]["grid_ids"] == ["inside"]
    assert rows[-0.5]["entrants"] == ["south"]
    assert rows[-0.5]["leavers"] == ["inside"]
    assert rows[0.5]["leavers"] == []
    assert rows[0.5]["entrants"] == []
    assert rows[0.5]["grid_ids"] == ["inside"]


def test_public_taxon_and_quality_tables_reconstruct_all_assignments() -> None:
    """Rebuild the cohort and estimates directly from deposited tables."""
    import csv
    import io
    import json
    import math
    from pathlib import Path
    import xml.etree.ElementTree as ET
    from zipfile import ZipFile

    from bijux_pollenomics_dev.landscape_history.landclim.classification import GROUPS
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells
    from bijux_pollenomics_dev.landscape_history.landclim.turnover import (
        summarize_turnover,
    )

    root = Path.cwd()
    geo = json.loads(
        (
            root / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
        ).read_text()
    )
    swedish = {
        str(f["properties"]["parent_grid_record_id"])
        for f in geo["features"]
        if f["properties"].get("dataset_id") == "937075"
        and f["properties"].get("country") == "Sweden"
    }
    quality_path = root / "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx"
    ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(quality_path) as workbook:
        book = ET.fromstring(workbook.read("xl/workbook.xml"))
        sheet = next(
            item
            for item in book.findall("x:sheets/x:sheet", ns)
            if item.get("name") == "GC_quality_by_TW"
        )
        relation_id = sheet.attrib[
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        ]
        relations = ET.fromstring(workbook.read("xl/_rels/workbook.xml.rels"))
        relation = next(item for item in relations if item.get("Id") == relation_id)
        target = relation.attrib["Target"]
        assert target == "worksheets/sheet2.xml"
        strings = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
        shared = ["".join(node.itertext()) for node in strings.findall("x:si", ns)]
        sheet = ET.fromstring(workbook.read("xl/" + target))
        rows = sheet.findall("x:sheetData/x:row", ns)

        def values(row: ET.Element) -> dict[str, str]:
            result = {}
            for cell in row.findall("x:c", ns):
                value = cell.findtext("x:v", default="", namespaces=ns)
                if cell.get("t") == "s":
                    value = shared[int(value)]
                column = "".join(c for c in cell.attrib["r"] if c.isalpha())
                result[column] = value
            return result

        header = values(rows[0])
        assert [header[c] for c in "ADEFGHIJK"] == [
            "LCGRID_ID",
            "0-100",
            "100-350",
            "350-700",
            "700-1200",
            "1200-1700",
            "1700-2200",
            "2200-2700",
            "2700-3200",
        ]
        quality = {row["A"]: row for item in rows[1:] if (row := values(item)).get("A")}
    archive = root / "data/landclim/raw/landclim_ii_reveals_results.zip"
    with ZipFile(archive) as source:
        raw = []
        for window in (2, 1):
            name = f"LANDCLIMII.RV.means.JUN2021/TW{window}.RV.estimates.jun21.csv"
            with source.open(name) as member:
                raw.append(
                    {
                        row["LCGRID_ID"]: row
                        for row in csv.DictReader(
                            io.TextIOWrapper(member, encoding="utf-8-sig")
                        )
                    }
                )
    fixed = {
        grid
        for grid in swedish
        if all(quality[grid].get(column) in ("1", "2") for column in "DEFGHIJK")
    }
    actual = sensitivity(load_cells(root))
    baseline = summarize_turnover(load_cells(root), WINDOWS[1], WINDOWS[0])[1]
    assert actual[2]["grid_ids"] == baseline["grid_ids"]
    assert abs(actual[2]["cancellation_pp"] - baseline["cancellation_pp"]) < 1e-10
    for result in actual:
        shift = result["shift_degrees"]
        selected = sorted(
            grid
            for grid in fixed
            if 58 + shift <= float(raw[0][grid]["latDD"]) < 61 + shift
        )
        assert result["grid_ids"] == selected
        weights = [
            math.cos(math.radians(float(raw[0][grid]["latDD"]))) for grid in selected
        ]
        deltas = [
            [
                sum(
                    float(raw[1][grid][taxon]) - float(raw[0][grid][taxon])
                    for taxon in taxa
                )
                for taxa in GROUPS.values()
            ]
            for grid in selected
        ]
        within = sum(
            weight * sum(abs(x) for x in row) / 2
            for weight, row in zip(weights, deltas, strict=True)
        ) / sum(weights)
        between = sum(
            abs(
                sum(
                    weight * row[i] for weight, row in zip(weights, deltas, strict=True)
                )
            )
            for i in range(len(GROUPS))
        ) / (2 * sum(weights))
        assert abs(result["within_cell_pp"] - within) < 1e-10
        assert abs(result["band_mean_pp"] - between) < 1e-10
        assert abs(result["cancellation_pp"] - (within - between)) < 1e-10


def test_empty_cohort_is_unavailable() -> None:
    """Leave unsupported assignments unquantified."""
    for row in sensitivity(()):
        assert row["cancellation_pp"] is None
        assert row["reason"] == "no_common_valid_cohort"


def test_reader_figure_and_values_match_source() -> None:
    """Keep the historical graphic and current comparator tied to source values."""
    import hashlib
    import json
    import math
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells

    directory = Path("reports/science/swedish-landscape-history/turnover")
    retained_bytes = (directory / "latitude-boundary.json").read_bytes()
    assert hashlib.sha256(retained_bytes).hexdigest() == (
        "8245442f60f5ed4ff2604d82b4cfd4644b31711ed52bdf50902e852097743cf0"
    )
    result = json.loads(retained_bytes)
    current = sensitivity(load_cells(Path.cwd()))
    assert len(result["bands"]) == len(current)
    for retained, observed in zip(result["bands"], current, strict=True):
        assert {k: v for k, v in retained.items() if k != "cancellation_pp"} == {
            k: v for k, v in observed.items() if k != "cancellation_pp"
        }
        if retained["within_cell_pp"] is None:
            assert retained["cancellation_pp"] is None
            assert observed["cancellation_pp"] is None
        else:
            assert retained["cancellation_pp"] == (
                retained["within_cell_pp"] - retained["band_mean_pp"]
            )
            assert observed["cancellation_pp"] >= 0
            assert math.isclose(
                observed["cancellation_pp"],
                retained["cancellation_pp"],
                rel_tol=0.0,
                abs_tol=1e-12,
            )
    svg = (directory / "latitude-boundary.svg").read_text()
    for row in result["bands"]:
        assert f"{row['cancellation_pp']:.4f} pp · {len(row['grid_ids'])} cells" in svg
