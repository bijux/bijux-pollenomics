from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import runpy
from typing import Literal
import unittest
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources.landclim.collection import (
    feature_key_from_center,
    feature_key_from_geometry,
    grid_geometry_from_nw_cell_label,
    parse_coordinate,
)

# Formal collection loads the core and developer test packages in one process.
write_xlsx = runpy.run_path(
    str(Path(__file__).resolve().parents[5] / "support/workbooks.py")
)["write_xlsx"]


class LandClimCoordinateNormalizationTests(unittest.TestCase):
    def test_landclim_grid_keys_match_between_workbook_and_csv_cells(self) -> None:
        geometry = grid_geometry_from_nw_cell_label("17°E 60°N")
        self.assertIsNotNone(geometry)
        if geometry is None:
            raise AssertionError("Expected grid geometry")
        self.assertEqual(
            feature_key_from_geometry(geometry), feature_key_from_center(17.5, 59.5)
        )

    def test_parse_coordinate_supports_decimal_and_dms_inputs(self) -> None:
        self.assertEqual(parse_coordinate("59.5"), 59.5)
        self.assertEqual(parse_coordinate("59.30.00N"), 59.5)
        self.assertEqual(parse_coordinate("17.30.00E"), 17.5)
        self.assertEqual(parse_coordinate("17.30.00W"), -17.5)
        self.assertEqual(parse_coordinate("59.30.00s"), -59.5)
        self.assertIsNone(parse_coordinate("59.30N"))
        self.assertIsNone(parse_coordinate(""))


@pytest.mark.parametrize("token", ["10.30.00X", "10.30.00Q"])
def test_unknown_dms_hemisphere_is_refused(token: str) -> None:
    with pytest.raises(ValueError, match="hemisphere"):
        parse_coordinate(token)


@pytest.mark.parametrize(
    ("token", "axis"),
    [
        ("10.30.00E", "latitude"),
        ("59.30.00N", "longitude"),
        ("91", "latitude"),
        ("181", "longitude"),
        ("nan", "latitude"),
        ("1_2", "latitude"),
        ("90.000000000000001", "latitude"),
        ("180.000000000000001", "longitude"),
        ("90.00.00.000000000001N", "latitude"),
        ("180.00.00.000000000001W", "longitude"),
        ("89.59.60.000000000001N", "latitude"),
    ],
)
def test_recognized_coordinate_must_match_its_axis(
    token: str, axis: Literal["latitude", "longitude"]
) -> None:
    with pytest.raises(ValueError, match="coordinate"):
        parse_coordinate(token, axis=axis)


def test_source_conventions_fractional_seconds_and_missing_values() -> None:
    assert parse_coordinate("90", axis="latitude") == 90
    assert parse_coordinate("89.59.60S", axis="latitude") == -90
    assert parse_coordinate("180.00.00W", axis="longitude") == -180
    assert parse_coordinate("9. 50.60E", axis="longitude") == pytest.approx(9.85)
    assert parse_coordinate("-17.30.00W", axis="longitude") == -17.5
    assert parse_coordinate("", axis="latitude") is None
    assert parse_coordinate("56.20.56.17N", axis="latitude") == pytest.approx(
        56 + 20 / 60 + 56.17 / 3600
    )


@pytest.mark.parametrize(
    "invalid",
    [
        "10.30.00X",
        "10.30.0..1E",
        "10..30.00E",
        "13.99.59E",
        "13.45.61E",
        "13.-1.59E",
        "180.00.00.000000000001E",
    ],
)
def test_malformed_coordinate_refuses_marquer_points_and_grid(
    tmp_path: Path, invalid: str
) -> None:
    from bijux_pollenomics.collection.sources.landclim import sites
    from bijux_pollenomics.collection.sources.landclim.time_windows.marquer import (
        _marquer_cell_geometries,
    )

    rows = [
        ["header"],
        ["GC-1", "site", "", "59.30.00N", "10.30.00E", "", "", "L"],
        ["", "site 2", "", "59.30.00N", invalid, "", "", "L"],
    ]
    workbook = tmp_path / "synthetic.xlsx"
    write_xlsx(workbook, {"Metadata": rows})
    with pytest.raises(ValueError, match="coordinate"):
        _marquer_cell_geometries(workbook)
    with (
        patch.object(sites, "classify_country", return_value="Denmark"),
        pytest.raises(ValueError, match="coordinate"),
    ):
        sites.marquer_site_records(workbook, (0, 50, 20, 70), {})


def test_fractional_seconds_reach_marquer_site_and_grid(tmp_path: Path) -> None:
    from bijux_pollenomics.collection.sources.landclim import sites
    from bijux_pollenomics.collection.sources.landclim.time_windows.marquer import (
        _marquer_cell_geometries,
    )

    rows = [
        ["header"],
        ["GC-1", "site", "", "59.30.00.5N", "10.30.00.5E", "", "", "L"],
    ]
    workbook = tmp_path / "synthetic.xlsx"
    write_xlsx(workbook, {"Metadata": rows})
    assert set(_marquer_cell_geometries(workbook)) == {"1"}
    with patch.object(sites, "classify_country", return_value="Denmark"):
        record = sites.marquer_site_records(workbook, (0, 50, 20, 70), {})[0]
    assert record.latitude == pytest.approx(59.5 + 0.5 / 3600)
    assert record.longitude == pytest.approx(10.5 + 0.5 / 3600)


def test_retained_marquer_longitude_refuses_mutated_minutes(tmp_path: Path) -> None:
    from hashlib import sha256

    from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows
    from bijux_pollenomics.collection.sources.landclim import sites

    root = Path(__file__).resolve().parents[8]
    workbook = root / "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx"
    assert (
        sha256(workbook.read_bytes()).hexdigest()
        == "d3076ebfc87a9a8f4bfa08698e49e95bf7c307a89990d1825f1d1ccddf719a05"
    )
    rows = read_xlsx_sheet_rows(workbook, "Metadata")
    targets = [row for row in rows if len(row) > 4 and row[1] == "Bjärsjöholmssjön"]
    assert len(targets) == 1 and targets[0][4] == "13.45.59E"
    assert parse_coordinate(targets[0][4], axis="longitude") == pytest.approx(
        13.766388888888889
    )
    targets[0][4] = "13.99.59E"
    modified = tmp_path / workbook.name
    write_xlsx(modified, {"Metadata": rows})
    with (
        patch.object(sites, "classify_country", return_value="Sweden"),
        pytest.raises(ValueError, match="coordinate minutes or seconds"),
    ):
        sites.marquer_site_records(modified, (-180, -90, 180, 90), {})


@pytest.mark.parametrize("missing", ["", "null", "None"])
def test_missing_marquer_coordinate_retains_existing_omission(
    tmp_path: Path, missing: str
) -> None:
    from bijux_pollenomics.collection.sources.landclim import sites
    from bijux_pollenomics.collection.sources.landclim.time_windows.marquer import (
        _marquer_cell_geometries,
    )

    rows = [
        ["header"],
        ["GC-1", "site", "", "59.30.00N", "10.30.00E", "", "", "L"],
        ["", "site 2", "", "59.30.00N", missing, "", "", "L"],
    ]
    workbook = tmp_path / "synthetic.xlsx"
    write_xlsx(workbook, {"Metadata": rows})
    assert set(_marquer_cell_geometries(workbook)) == {"1"}
    with patch.object(sites, "classify_country", return_value="Denmark"):
        assert len(sites.marquer_site_records(workbook, (0, 50, 20, 70), {})) == 1


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("-10.20.59E", -Fraction(10 * 3600 + 20 * 60 + 59, 3600)),
        ("-9.24.57E", -Fraction(9 * 3600 + 24 * 60 + 57, 3600)),
        ("-0.30.00E", -Fraction(1, 2)),
        ("-17.30.00W", -Fraction(35, 2)),
        ("-59.30.00N", -Fraction(119, 2)),
        ("-59.30.00S", -Fraction(119, 2)),
    ],
)
def test_signed_source_degrees_apply_to_the_entire_dms_magnitude(
    token: str, expected: Fraction
) -> None:
    # Published signed degrees express a signed magnitude on the named axis.
    assert parse_coordinate(token) == pytest.approx(float(expected), rel=0, abs=2e-15)


def test_native_signed_longitude_is_preserved_in_site_projection(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.collection.sources.landclim.collection import (
        landclim_i_site_records,
    )

    path = tmp_path / "native-signed-coordinate.xlsx"
    write_xlsx(
        path,
        {
            "SiteData": [
                [
                    "Country",
                    "Site name",
                    "Source",
                    "Latitude",
                    "Longitude",
                    "Elevation",
                    "Area",
                    "Basin",
                ],
                ["", "", "", "", "", "", "", "0-100 cal BP"],
                [
                    "SWE",
                    "Coordinate control",
                    "Native-token control",
                    "59.30.00N",
                    "-10.20.59E",
                    "",
                    "",
                    "L",
                ],
            ]
        },
    )
    [record] = landclim_i_site_records(path, (-11.0, 59.0, -9.0, 60.0), {})
    assert record.longitude == pytest.approx(
        -float(Fraction(37259, 3600)), rel=0, abs=2e-15
    )
    assert record.latitude == 59.5
    assert record.time_start_bp == 0 and record.time_end_bp == 100


if __name__ == "__main__":
    unittest.main()
