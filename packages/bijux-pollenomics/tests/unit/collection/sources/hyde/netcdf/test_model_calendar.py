"""The retained idealized calendar is not a historical-year conversion."""

from __future__ import annotations

from collections.abc import Sequence
from copy import copy
from dataclasses import replace
import os
from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics.collection.sources.hyde.netcdf import (
    HydeNetcdfDeclarationInventory,
    decode_hyde_model_time,
    read_hyde_netcdf_declaration_inventory,
)
from bijux_pollenomics.collection.sources.hyde.netcdf.reading import (
    _read_hyde_netcdf_declaration_inventory,
)
from bijux_pollenomics.collection.sources.quarantine import IntakeRefusal

from .support import write_inputs


def _inventory(tmp_path: Path) -> HydeNetcdfDeclarationInventory:
    inputs = write_inputs(tmp_path)
    return _read_hyde_netcdf_declaration_inventory(
        file_inventory_path=cast(Path, inputs["file_inventory_path"]),
        expected_file_inventory_sha256=cast(
            str, inputs["expected_file_inventory_sha256"]
        ),
        inventory_report_path=cast(Path, inputs["inventory_report_path"]),
        expected_inventory_report_sha256=cast(
            str, inputs["expected_inventory_report_sha256"]
        ),
        header_inventory_path=cast(Path, inputs["header_inventory_path"]),
        expected_header_inventory_sha256=cast(
            str, inputs["expected_header_inventory_sha256"]
        ),
        conflict_report_path=cast(Path, inputs["conflict_report_path"]),
        expected_conflict_report_sha256=cast(
            str, inputs["expected_conflict_report_sha256"]
        ),
    )


def _with_offsets(
    inventory: HydeNetcdfDeclarationInventory, offsets: Sequence[float]
) -> HydeNetcdfDeclarationInventory:
    result = copy(inventory)
    time = next(axis for axis in inventory.axes if axis.name == "time")
    object.__setattr__(
        result, "axes", (replace(time, coordinate_values=tuple(offsets)),)
    )
    return result


def _reference(days: int) -> tuple[int, int, int]:
    # Independently advance across years and months from the declared epoch.
    remaining = 120 + days
    year = 1
    while remaining < 0:
        year -= 1
        remaining += 365
    while remaining >= 365:
        year += 1
        remaining -= 365
    for month, length in enumerate((31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31), 1):
        if remaining < length:
            return year, month, remaining + 1
        remaining -= length
    raise AssertionError("unreachable")


def test_decoder_handles_year_zero_negative_offsets_and_noleap_february(
    tmp_path: Path,
) -> None:
    offsets = [-486.0, -485.0, -365.0, -121.0, -120.0, -62.0, -61.0, -1.0, 0.0, 365.0]
    product = decode_hyde_model_time(_with_offsets(_inventory(tmp_path), offsets))
    assert product.calendar == "365_day"
    assert product.units == "days since 1-5-1 00:00:00"
    assert product.year_numbering == "astronomical_model_year_zero"
    assert [date.source_days for date in product.dates] == offsets
    assert [(date.year, date.month, date.day) for date in product.dates] == [
        _reference(int(value)) for value in offsets
    ]
    assert (product.dates[1].year, product.dates[1].month, product.dates[1].day) == (
        0,
        1,
        1,
    )
    assert (product.dates[6].year, product.dates[6].month, product.dates[6].day) == (
        1,
        3,
        1,
    )


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 0.5, float(2**53)])
def test_decoder_refuses_unsupported_offsets(tmp_path: Path, value: float) -> None:
    with pytest.raises(IntakeRefusal, match="hyde_model_time_offset_unsupported"):
        decode_hyde_model_time(_with_offsets(_inventory(tmp_path), [value]))


def test_decoder_rejects_other_declarations_and_keeps_admission(tmp_path: Path) -> None:
    inventory = _inventory(tmp_path)
    time = next(axis for axis in inventory.axes if axis.name == "time")
    modified = copy(inventory)
    object.__setattr__(modified, "axes", (replace(time, calendar="standard"),))
    with pytest.raises(IntakeRefusal, match="hyde_model_time_declaration_unsupported"):
        decode_hyde_model_time(modified)
    assert inventory.canonical_bp_conversion_allowed is False
    assert inventory.rights_cleared is False
    assert inventory.publication_allowed is False


@pytest.mark.skipif(
    os.environ.get("BIJUX_RUN_HYDE_MODEL_CALENDAR_REAL") != "1",
    reason="explicit opt-in and retained private declaration inputs required",
)
def test_retained_declarations_decode_against_independent_calendar() -> None:
    root_value = os.environ.get("BIJUX_HYDE_SOURCE_CUSTODY_ROOT")
    assert root_value
    root = Path(root_value) / "source-declarations"
    inventory = read_hyde_netcdf_declaration_inventory(
        file_inventory_path=root / "files.jsonl",
        inventory_report_path=root / "file-inventory-report.json",
        header_inventory_path=root / "netcdf-metadata.json",
        conflict_report_path=root / "conflict-report.json",
    )
    result = decode_hyde_model_time(inventory)
    assert len(inventory.files) == 48
    assert len(result.dates) == 128
    assert all(
        (item.year, item.month, item.day) == _reference(int(item.source_days))
        for item in result.dates
    )
    assert inventory.canonical_bp_conversion_allowed is False
    assert inventory.publication_allowed is False
