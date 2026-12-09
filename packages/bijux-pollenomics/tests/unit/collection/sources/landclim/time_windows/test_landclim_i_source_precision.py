"""Public LandClim I importer preserves detectable uncertainty support."""

from io import BytesIO
from pathlib import Path
import re
from typing import Any, cast
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from bijux_pollenomics.collection.intake.workbooks import CapturedWorkbook
from bijux_pollenomics.collection.sources.landclim import time_windows
from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i_source import (
    capture_landclim_i_workbook,
)
from tests.support.workbooks import write_xlsx

from .test_landclim_i_physical_identity import BOUNDARIES, HEADER, NORTH


@pytest.mark.parametrize("token", ["1e-400", "-1e-400"])
@pytest.mark.parametrize("numeric_xml", [False, True])
def test_public_builder_refuses_uncertainty_lost_to_float(
    tmp_path: Path, token: str, numeric_xml: bool
) -> None:
    paths = {}
    for filename in (
        "landclim_i_land_cover_types.xlsx",
        "landclim_i_plant_functional_types.xlsx",
    ):
        path = tmp_path / filename
        write_xlsx(
            path,
            {
                "2700-3200BPmeanLC": [["Means"], [*HEADER], [*NORTH]],
                "2700-3200BPSE": [["Errors"], [*HEADER], [*NORTH[:4], token, "0.02"]],
            },
        )
        if numeric_xml:
            payload = path.read_bytes()
            with (
                ZipFile(BytesIO(payload)) as source,
                ZipFile(path, "w", ZIP_DEFLATED) as output,
            ):
                for member in source.infolist():
                    content = source.read(member)
                    if member.filename == "xl/worksheets/sheet2.xml":
                        content, count = re.subn(
                            rb'<c r="E3" t="s"><v>\d+</v></c>',
                            f'<c r="E3"><v>{token}</v></c>'.encode(),
                            content,
                        )
                        assert count == 1
                    output.writestr(member, content)
        paths[filename] = path
    paths["landclim_ii_reveals_results.zip"] = tmp_path / "unused.zip"
    paths["landclim_ii_grid_cell_quality.xlsx"] = tmp_path / "unused.xlsx"
    with (
        patch.object(time_windows, "_merge_landclim_ii_time_windows"),
        patch.object(time_windows, "landclim_ii_quality_lookup", return_value={}),
        pytest.raises(ValueError, match="LandClim I.*uncertainty.*underflow"),
    ):
        time_windows.build_landclim_temporal_grid_geojson(
            paths, (5, 49, 8, 55), BOUNDARIES
        )


@pytest.mark.parametrize("token", ["0", "-0.0", "0e-400", "5e-324"])
def test_public_builder_accepts_exact_zero_and_subnormal(
    tmp_path: Path, token: str
) -> None:
    paths = {}
    for filename in (
        "landclim_i_land_cover_types.xlsx",
        "landclim_i_plant_functional_types.xlsx",
    ):
        path = tmp_path / filename
        write_xlsx(
            path,
            {
                "2700-3200BPmeanLC": [["Means"], [*HEADER], [*NORTH]],
                "2700-3200BPSE": [["Errors"], [*HEADER], [*NORTH[:4], token, "0.02"]],
            },
        )
        paths[filename] = path
    paths["landclim_ii_reveals_results.zip"] = tmp_path / "unused.zip"
    paths["landclim_ii_grid_cell_quality.xlsx"] = tmp_path / "unused.xlsx"
    with (
        patch.object(time_windows, "_merge_landclim_ii_time_windows"),
        patch.object(time_windows, "landclim_ii_quality_lookup", return_value={}),
    ):
        result = time_windows.build_landclim_temporal_grid_geojson(
            paths, (5, 49, 8, 55), BOUNDARIES
        )
    values = cast(Any, result)["features"][0]["properties"]["standard_errors"][
        "land_cover_types"
    ]
    assert values["fixture-a"] == float(token)


def test_builder_merges_the_captured_bytes_after_source_replacement(
    tmp_path: Path,
) -> None:
    paths = {}
    for filename in (
        "landclim_i_land_cover_types.xlsx",
        "landclim_i_plant_functional_types.xlsx",
    ):
        path = tmp_path / filename
        write_xlsx(
            path,
            {
                "2700-3200BPmeanLC": [["Means"], [*HEADER], [*NORTH]],
                "2700-3200BPSE": [["Errors"], [*HEADER], [*NORTH[:4], "0.01", "0.02"]],
            },
        )
        paths[filename] = path
    paths["landclim_ii_reveals_results.zip"] = tmp_path / "unused.zip"
    paths["landclim_ii_grid_cell_quality.xlsx"] = tmp_path / "unused.xlsx"

    def replace_after_capture(path: Path) -> CapturedWorkbook:
        captured = capture_landclim_i_workbook(path)
        path.write_bytes(b"replaced")
        return captured

    with (
        patch.object(
            time_windows,
            "capture_landclim_i_workbook",
            side_effect=replace_after_capture,
        ),
        patch.object(time_windows, "_merge_landclim_ii_time_windows"),
        patch.object(time_windows, "landclim_ii_quality_lookup", return_value={}),
    ):
        result = time_windows.build_landclim_temporal_grid_geojson(
            paths, (5, 49, 8, 55), BOUNDARIES
        )
    values = cast(Any, result)["features"][0]["properties"]["standard_errors"][
        "land_cover_types"
    ]
    assert values["fixture-a"] == 0.01


def test_unselected_uncertainty_row_is_still_validated(tmp_path: Path) -> None:
    path = tmp_path / "outside.xlsx"
    outside: list[object] = [*NORTH[:2], "6°E 80°N", NORTH[3], "1e-400", "0.02"]
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], [*HEADER], [*NORTH]],
            "2700-3200BPSE": [
                ["Errors"],
                [*HEADER],
                [*NORTH[:4], "0.01", "0.02"],
                outside,
            ],
        },
    )
    with pytest.raises(ValueError, match="LandClim I.*uncertainty.*underflow"):
        capture_landclim_i_workbook(path)
