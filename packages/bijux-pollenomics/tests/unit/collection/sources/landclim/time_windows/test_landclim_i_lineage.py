"""Source value lineage is selected by physical cell and paired workbook rows."""

import os
from pathlib import Path

import pytest

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows_bytes
from bijux_pollenomics.collection.sources.landclim.time_windows import (
    landclim_i,
    read_xlsx_sheet_rows,
)
from bijux_pollenomics.collection.sources.landclim.time_windows import (
    value_lineage as landclim_i_lineage,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i import (
    _merge_landclim_i_time_windows,
)
from tests.support.workbooks import write_xlsx

ROOT = Path(
    os.environ.get(
        "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[8])
    )
)
PHYSICAL = "18.000000,68.000000,19.000000,69.000000"
HEADER: list[object] = [
    "LCGRID_",
    "LCGRID_ID",
    "Cell",
    "Cell label",
    "fixture-a",
    "fixture-b",
]
NORTH: list[object] = [
    "source-owner-a",
    "522",
    "6°E 53°N",
    "synthetic north",
    "0.1",
    "0.9",
]
SOUTH: list[object] = [
    "source-owner-b",
    "522",
    "6°E 51°N",
    "synthetic south",
    "0.7",
    "0.3",
]
BOUNDARIES: dict[str, dict[str, object]] = {
    name: {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [[5, south], [8, south], [8, north], [5, north], [5, south]]
                    ],
                },
            }
        ],
    }
    for name, south, north in [("Netherlands", 52, 54), ("Germany", 49, 52)]
}


def test_native_sample_has_four_exact_rows() -> None:
    result = landclim_i_lineage.inspect_cell(
        ROOT, physical_cell=PHYSICAL, source_grid_id="1434", window="0-100 BP"
    )
    assert result["source_grid_id"] == "1434"
    assert result["dataset_license"] == "CC BY 4.0"
    assert "Gaillard" in result["dataset_attribution"]
    assert len(result["components"]) == 2
    for component in result["components"]:
        assert component["mean"]["row"] == 15
        assert component["standard_error"]["row"] == 15
        assert component["mean"]["sheet"] == "0-100BPmeanLC"
        assert component["standard_error"]["sheet"] == "0-100BPSE"
    assert result["values"]["land_cover_types"]["Evergreen Trees"] == 0.100172
    assert result["standard_errors"]["plant_functional_types"]["TBE1"] == 0.0131601
    for component in result["components"]:
        workbook = ROOT / "data/landclim/raw" / component["workbook"]
        for kind, field, columns in (
            ("mean", "values", "mean_columns"),
            ("standard_error", "standard_errors", "standard_error_columns"),
        ):
            locator = component[kind]
            rows = read_xlsx_sheet_rows(workbook, locator["sheet"])
            source_row = rows[locator["row"] - 1]
            for variable, column in component[columns].items():
                assert (
                    float(source_row[column - 1])
                    == result[field][component["group"]][variable]
                )


def test_native_literals_preserve_exact_excel_decimal_text() -> None:
    result = landclim_i_lineage.inspect_cell(
        ROOT,
        physical_cell=PHYSICAL,
        source_grid_id="1434",
        window="0-100 BP",
        source_literals=True,
    )
    literal = result["source_literals"]["land_cover_types"]["mean"]["Summergreen Trees"]
    assert literal == "0.68131799999999998"
    assert float(literal) == result["values"]["land_cover_types"]["Summergreen Trees"]
    without_literals = dict(result)
    without_literals.pop("source_literals")
    assert without_literals == landclim_i_lineage.inspect_cell(
        ROOT, physical_cell=PHYSICAL, source_grid_id="1434", window="0-100 BP"
    )


def test_native_literals_refuse_changed_cell_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = read_xlsx_sheet_rows_bytes

    def altered(payload: bytes, sheet: str) -> list[list[str]]:
        rows = original(payload, sheet)
        if sheet == "0-100BPSE":
            rows[14][6] = "0.987654321"
        return rows

    monkeypatch.setattr(landclim_i_lineage, "_read_xlsx_sheet_rows_bytes", altered)
    with pytest.raises(ValueError, match="native literal differs"):
        landclim_i_lineage.inspect_cell(
            ROOT,
            physical_cell=PHYSICAL,
            source_grid_id="1434",
            window="0-100 BP",
            source_literals=True,
        )


def test_duplicate_grid_id_does_not_replace_physical_identity() -> None:
    with pytest.raises(ValueError, match="identity"):
        landclim_i_lineage.inspect_cell(
            ROOT,
            physical_cell=PHYSICAL,
            source_grid_id="522",
            window="5700-6200 BP",
            source_literals=True,
        )


def test_changed_workbook_pin_refuses_before_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(
        landclim_i_lineage.WORKBOOK_PINS, "landclim_i_land_cover_types.xlsx", "0" * 64
    )
    with pytest.raises(ValueError, match="identity"):
        landclim_i_lineage.inspect_cell(
            ROOT, physical_cell=PHYSICAL, source_grid_id="1434", window="0-100 BP"
        )


def test_wrong_source_id_is_refused() -> None:
    with pytest.raises(ValueError, match="identity"):
        landclim_i_lineage.inspect_cell(
            ROOT, physical_cell=PHYSICAL, source_grid_id="999999", window="0-100 BP"
        )


def test_changed_owner_file_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "landclim_i.py"
    path.write_text("changed", encoding="utf-8")
    monkeypatch.setattr(landclim_i, "__file__", str(path))
    with pytest.raises(ValueError, match="owner identity"):
        landclim_i_lineage.inspect_cell(
            ROOT, physical_cell=PHYSICAL, source_grid_id="1434", window="0-100 BP"
        )


def test_cli_prints_lineage_without_writing(tmp_path: Path) -> None:
    import json
    import subprocess
    import sys

    src = Path(__file__).resolve().parents[6] / "src"
    env = dict(os.environ, PYTHONPATH=str(src), PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics.collection.sources.landclim.time_windows.value_lineage",
            "--repository",
            str(ROOT),
            "--physical-cell",
            PHYSICAL,
            "--source-grid-id",
            "1434",
            "--window",
            "0-100 BP",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["source_grid_id"] == "1434"
    assert list(tmp_path.iterdir()) == []


def test_opt_in_lineage_uses_physical_identity_and_native_rows(tmp_path: Path) -> None:
    path = tmp_path / "lineage.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER, NORTH, SOUTH],
            "2700-3200BPSE": [
                ["Errors"],
                HEADER,
                [*SOUTH[:4], "0.03", "0.04"],
                [*NORTH[:4], "0.01", "0.02"],
            ],
        },
    )
    features: dict[tuple[str, str, str], dict[str, object]] = {}
    lineage: list[dict[str, object]] = []
    _merge_landclim_i_time_windows(
        features,
        path,
        value_group="land_cover_types",
        bbox=(5, 49, 8, 55),
        country_boundaries=BOUNDARIES,
        lineage=lineage,
    )
    assert len(lineage) == 2
    north = next(
        row
        for row in lineage
        if row["physical_cell"] == "6.000000,52.000000,7.000000,53.000000"
    )
    assert north["source_grid_id"] == "522"
    assert north["mean"] == {"sheet": "2700-3200BPmeanLC", "row": 3}
    assert north["standard_error"] == {"sheet": "2700-3200BPSE", "row": 4}
    assert north["variables"] == ["fixture-a", "fixture-b"]


def test_lineage_is_not_partially_published_on_later_refusal(tmp_path: Path) -> None:
    path = tmp_path / "lineage-invalid.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER, NORTH, NORTH],
            "2700-3200BPSE": [["Errors"], HEADER, [*NORTH[:4], "0.01", "0.02"]],
        },
    )
    features: dict[tuple[str, str, str], dict[str, object]] = {}
    lineage: list[dict[str, object]] = [{"sentinel": True}]
    with pytest.raises(ValueError, match="repeat physical cell"):
        _merge_landclim_i_time_windows(
            features,
            path,
            value_group="land_cover_types",
            bbox=(5, 49, 8, 55),
            country_boundaries=BOUNDARIES,
            lineage=lineage,
        )
    assert lineage == [{"sentinel": True}]
    assert features == {}


def test_lineage_refuses_gapped_native_row_numbers(tmp_path: Path) -> None:
    from io import BytesIO
    from zipfile import ZipFile

    path = tmp_path / "gapped.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER, NORTH],
            "2700-3200BPSE": [["Errors"], HEADER, [*NORTH[:4], "0.01", "0.02"]],
        },
    )
    output = BytesIO()
    with ZipFile(path) as source, ZipFile(output, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "xl/worksheets/sheet1.xml":
                assert b'<row r="3">' in data
                data = data.replace(b'<row r="3">', b'<row r="4">')
            target.writestr(name, data)
    path.write_bytes(output.getvalue())
    with pytest.raises(ValueError, match="row numbers"):
        _merge_landclim_i_time_windows(
            {},
            path,
            value_group="land_cover_types",
            bbox=(5, 49, 8, 55),
            country_boundaries=BOUNDARIES,
            lineage=[],
        )


def test_lineage_refuses_mismatched_cell_row_reference(tmp_path: Path) -> None:
    from io import BytesIO
    from zipfile import ZipFile

    path = tmp_path / "bad-cell.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER, NORTH],
            "2700-3200BPSE": [["Errors"], HEADER, [*NORTH[:4], "0.01", "0.02"]],
        },
    )
    output = BytesIO()
    with ZipFile(path) as source, ZipFile(output, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "xl/worksheets/sheet1.xml":
                assert b'r="A3"' in data
                data = data.replace(b'r="A3"', b'r="A4"')
            target.writestr(name, data)
    path.write_bytes(output.getvalue())
    with pytest.raises(ValueError, match="cell references"):
        _merge_landclim_i_time_windows(
            {},
            path,
            value_group="land_cover_types",
            bbox=(5, 49, 8, 55),
            country_boundaries=BOUNDARIES,
            lineage=[],
        )


def test_changed_numeric_validator_owner_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "landclim_i_source.py"
    path.write_text("changed", encoding="utf-8")
    monkeypatch.setattr(landclim_i_lineage.landclim_i_source, "__file__", str(path))
    with pytest.raises(
        ValueError, match=r"owner identity differs: landclim_i_source.py"
    ):
        landclim_i_lineage.inspect_cell(
            ROOT, physical_cell=PHYSICAL, source_grid_id="1434", window="0-100 BP"
        )
