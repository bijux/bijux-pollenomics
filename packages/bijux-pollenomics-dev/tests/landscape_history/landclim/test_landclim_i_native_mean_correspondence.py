"""Bind the reported LandClim I mean discrepancy to current source consumption."""

from decimal import Decimal
import hashlib
import math
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.landclim.time_windows import (
    read_xlsx_sheet_rows,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i import (
    _merge_landclim_i_time_windows,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.value_lineage import (
    WORKBOOK_PINS,
)

PFT = "landclim_i_plant_functional_types.xlsx"
LCT = "landclim_i_land_cover_types.xlsx"
SHEET = "2700-3200BPmeanLC"
CELL = "-5.000000,56.000000,-4.000000,57.000000"
WINDOW = "2700-3200 BP"
BOUNDARIES = {
    "synthetic": {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[-6, 55], [-3, 55], [-3, 59], [-6, 59], [-6, 55]]],
                },
            }
        ],
    }
}


def assert_native_conversion(source: dict[str, str], output: dict[str, float]) -> None:
    """Require each native decimal's own binary64 conversion on the same axis."""
    assert source.keys() == output.keys()
    assert all(output[key] == float(value) for key, value in source.items())


def test_conversion_guard_refuses_alteration_and_renormalization() -> None:
    source = {"a": "0.2", "b": "0.7"}
    converted = {key: float(value) for key, value in source.items()}
    assert_native_conversion(source, converted)
    altered = dict(converted)
    altered["a"] = math.nextafter(altered["a"], math.inf)
    with pytest.raises(AssertionError):
        assert_native_conversion(source, altered)
    normalized = {
        key: value / sum(converted.values()) for key, value in converted.items()
    }
    with pytest.raises(AssertionError):
        assert_native_conversion(source, normalized)
    with pytest.raises(AssertionError):
        assert_native_conversion({"a": "0.2000001", "b": "0.7"}, converted)


def test_real_discrepant_means_reach_reader_without_renormalization() -> None:
    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    paths = [root / "data/landclim/raw" / name for name in (PFT, LCT)]
    if not all(path.is_file() for path in paths):
        pytest.skip("retained LandClim I workbooks not selected")
    features: dict[tuple[str, str, str], dict[str, Any]] = {}
    lineage: list[dict[str, Any]] = []
    native: dict[str, dict[str, str]] = {}
    for path, group in zip(
        paths, ("plant_functional_types", "land_cover_types"), strict=True
    ):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == WORKBOOK_PINS[path.name]
        rows = read_xlsx_sheet_rows(path, SHEET)
        header, row = rows[1], rows[105]
        assert row[:4] == ["912", "811", "5°W 57°N", "RF"]
        native[group] = dict(zip(header[4:], row[4:], strict=True))
        _merge_landclim_i_time_windows(
            features,
            path,
            value_group=group,
            bbox=(-6, 55, -3, 59),
            country_boundaries=BOUNDARIES,
            lineage=lineage,
        )
        assert hashlib.sha256(path.read_bytes()).hexdigest() == WORKBOOK_PINS[path.name]
    feature = features[("897303", CELL, WINDOW)]
    selected = [
        row
        for row in lineage
        if row["physical_cell"] == CELL and row["window"] == WINDOW
    ]
    assert len(selected) == 2
    for entry in selected:
        group = entry["group"]
        assert entry["source_grid_id"] == "811" and entry["mean"] == {
            "sheet": SHEET,
            "row": 106,
        }
        assert_native_conversion(
            native[group], feature["properties"]["reconstruction_values"][group]
        )
    original = feature["properties"]["reconstruction_values"]["plant_functional_types"]
    altered = dict(original)
    altered["IBE"] = math.nextafter(altered["IBE"], math.inf)
    with pytest.raises(AssertionError):
        assert_native_conversion(native["plant_functional_types"], altered)
    normalized = {
        key: value / sum(original.values()) for key, value in original.items()
    }
    with pytest.raises(AssertionError):
        assert_native_conversion(native["plant_functional_types"], normalized)
    pft = {
        key: Decimal(value) for key, value in native["plant_functional_types"].items()
    }
    lct = {key: Decimal(value) for key, value in native["land_cover_types"].items()}
    assert len(pft) == 11 and len(lct) == 3
    assert sum(pft.values()) == Decimal("0.994443399999999961")
    assert sum(lct.values()) == Decimal("1.00000000000000003")
    assert lct["Open Grass/Herb"] - pft["LSE"] - pft["GL"] == Decimal(
        "0.005556600000000029"
    )
    assert abs(lct["Evergreen Trees"] - pft["IBE"]) < Decimal("1e-16")
    assert abs(lct["Summergreen Trees"] - pft["IBS"] - pft["TSD"]) < Decimal("1e-16")
