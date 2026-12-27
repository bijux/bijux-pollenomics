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


@pytest.mark.parametrize(
    ("mean", "error", "diagnostic"),
    [
        (
            "corrupt",
            "corrupt",
            r"mean.*invalid numeric token.*meanLC.*row 3.*fixture-a",
        ),
        (
            "corrupt",
            "0.01",
            r"mean.*invalid numeric token.*meanLC.*row 3.*fixture-a",
        ),
        (
            "0.1",
            "corrupt",
            r"uncertainty.*invalid numeric token.*SE.*row 3.*fixture-a",
        ),
        ("1e-400", "0.01", r"mean.*underflow.*meanLC.*row 3.*fixture-a"),
        ("0.1", "-1e-400", r"uncertainty.*underflow.*SE.*row 3.*fixture-a"),
        (
            "inf",
            "0.01",
            r"mean.*invalid numeric token.*meanLC.*row 3.*fixture-a",
        ),
    ],
)
def test_public_builder_refuses_malformed_and_unrepresentable_tokens(
    tmp_path: Path, mean: str, error: str, diagnostic: str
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
                "2700-3200BPmeanLC": [["Means"], HEADER, [*NORTH[:4], mean, "0.9"]],
                "2700-3200BPSE": [["Errors"], HEADER, [*NORTH[:4], error, "0.02"]],
            },
        )
        paths[filename] = path
    paths["landclim_ii_reveals_results.zip"] = tmp_path / "unused.zip"
    paths["landclim_ii_grid_cell_quality.xlsx"] = tmp_path / "unused.xlsx"
    with (
        patch.object(time_windows, "_merge_landclim_ii_time_windows"),
        patch.object(time_windows, "landclim_ii_quality_lookup", return_value={}),
        pytest.raises(ValueError, match=diagnostic),
    ):
        time_windows.build_landclim_temporal_grid_geojson(
            paths, (5, 49, 8, 55), BOUNDARIES
        )


@pytest.mark.parametrize("marker", ["", "No data"])
def test_missing_source_markers_remain_missing_not_zero(
    tmp_path: Path, marker: str
) -> None:
    path = tmp_path / "missing.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER, [*NORTH[:4], marker, "0.9"]],
            "2700-3200BPSE": [["Errors"], HEADER, [*NORTH[:4], marker, "0.02"]],
        },
    )
    capture_landclim_i_workbook(path)
    from .test_landclim_i_physical_identity import _merge

    result = _merge(
        path, [[*NORTH[:4], marker, "0.9"]], errors=[[*NORTH[:4], marker, "0.02"]]
    )
    values = next(iter(result.values()))["properties"]["reconstruction_values"][
        "land_cover_types"
    ]
    assert values == {"fixture-b": 0.9}


def test_source_refuses_unmatched_declared_fields_before_silent_pairing(
    tmp_path: Path,
) -> None:
    path = tmp_path / "headers.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER, [*NORTH[:4], "No data", "0.9"]],
            "2700-3200BPSE": [
                ["Errors"],
                [*HEADER[:4], "different", "fixture-b"],
                [*NORTH[:4], "No data", "0.02"],
            ],
        },
    )
    with pytest.raises(ValueError, match="declared fields differ.*meanLC.*SE"):
        capture_landclim_i_workbook(path)


@pytest.mark.parametrize("token", ["0", "-0.0", "0e-400", "5e-324"])
def test_source_mean_preserves_zero_and_representable_subnormal(
    tmp_path: Path, token: str
) -> None:
    from .test_landclim_i_physical_identity import _merge

    result = _merge(tmp_path / "mean.xlsx", [[*NORTH[:4], token, "0.9"]])
    values = next(iter(result.values()))["properties"]["reconstruction_values"][
        "land_cover_types"
    ]
    assert values["fixture-a"] == float(token)


def test_source_reports_actual_native_row_for_gapped_sheet(tmp_path: Path) -> None:
    path = tmp_path / "gapped.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER, [*NORTH[:4], "invalid", "0.9"]],
            "2700-3200BPSE": [["Errors"], HEADER, [*NORTH[:4], "0.01", "0.02"]],
        },
    )
    payload = path.read_bytes()
    with (
        ZipFile(BytesIO(payload)) as source,
        ZipFile(path, "w", ZIP_DEFLATED) as output,
    ):
        for member in source.infolist():
            content = source.read(member)
            if member.filename == "xl/worksheets/sheet1.xml":
                content = content.replace(b'<row r="3">', b'<row r="7">')
                content = re.sub(rb'(<c r="[A-Z]+)3(")', rb"\g<1>7\2", content)
            output.writestr(member, content)
    with pytest.raises(ValueError, match=r"meanLC.*row 7.*fixture-a"):
        capture_landclim_i_workbook(path)


def test_later_invalid_mean_does_not_mutate_existing_cell(tmp_path: Path) -> None:
    from copy import deepcopy

    from .test_landclim_i_physical_identity import _merge

    features = _merge(tmp_path / "good.xlsx", [NORTH])
    baseline = deepcopy(features)
    with pytest.raises(ValueError, match="invalid numeric token"):
        _merge(
            tmp_path / "bad.xlsx", [[*NORTH[:4], "invalid", "0.9"]], features=features
        )
    assert features == baseline


def test_source_refuses_values_without_declared_column_on_both_sheets(
    tmp_path: Path,
) -> None:
    path = tmp_path / "undeclared.xlsx"
    bad_header = [*HEADER[:4], "", "fixture-b"]
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], bad_header, [*NORTH[:4], "0.1", "0.9"]],
            "2700-3200BPSE": [["Errors"], bad_header, [*NORTH[:4], "0.01", "0.02"]],
        },
    )
    with pytest.raises(ValueError, match=r"undeclared value.*meanLC.*row 3.*column 5"):
        capture_landclim_i_workbook(path)


@pytest.mark.parametrize("error_rows", [None, [["Errors"], HEADER]])
def test_capture_refuses_missing_or_short_paired_error_sheet(
    tmp_path: Path, error_rows: list[list[str]] | None
) -> None:
    path = tmp_path / "missing-pair.xlsx"
    sheets = {"2700-3200BPmeanLC": [["Means"], HEADER, NORTH]}
    if error_rows is not None:
        sheets["2700-3200BPSE"] = error_rows
    write_xlsx(path, sheets)
    with pytest.raises(
        ValueError, match=r"standard-error sheet 2700-3200BPSE.*(missing|data rows)"
    ):
        capture_landclim_i_workbook(path)


def test_capture_refuses_short_mean_sheet(tmp_path: Path) -> None:
    path = tmp_path / "short-mean.xlsx"
    write_xlsx(
        path,
        {
            "2700-3200BPmeanLC": [["Means"], HEADER],
            "2700-3200BPSE": [["Errors"], HEADER, NORTH],
        },
    )
    with pytest.raises(
        ValueError, match=r"mean sheet 2700-3200BPmeanLC.*missing data rows"
    ):
        capture_landclim_i_workbook(path)
