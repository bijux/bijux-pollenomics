"""Bind repeated source project IDs to actual consumed physical cells."""

import hashlib
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.landclim.time_windows import (
    list_xlsx_sheet_names,
    read_xlsx_sheet_rows,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i import (
    _merge_landclim_i_time_windows,
)
from bijux_pollenomics.core.repository import repository_data_root

BOUNDARIES = {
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


@pytest.mark.parametrize(
    "filename,group",
    [
        ("landclim_i_land_cover_types.xlsx", "land_cover_types"),
        ("landclim_i_plant_functional_types.xlsx", "plant_functional_types"),
    ],
)
def test_real_repeated_project_id_preserves_source_owners_and_consumed_values(
    filename: str, group: str
) -> None:
    """Bind actual two-cell results to native rows, including no-data exclusions."""
    from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i_cells import (
        physical_cell_key,
    )

    path = repository_data_root(__file__) / "landclim" / "raw" / filename
    if not path.is_file():
        pytest.skip("retained LandClim I workbook is unavailable")
    from bijux_pollenomics.collection.sources.landclim.time_windows.value_lineage import (
        WORKBOOK_PINS,
    )

    assert hashlib.sha256(path.read_bytes()).hexdigest() == WORKBOOK_PINS[filename]
    owners = {
        "6.000000,52.000000,7.000000,53.000000": (169, "1123", "6°E 53°N", "6.53 NLD"),
        "6.000000,50.000000,7.000000,51.000000": (189, "1223", "6°E 51°N", "6.51 DEU"),
    }
    panels = [
        name for name in list_xlsx_sheet_names(path) if name.endswith(("meanLC", "SE"))
    ]
    assert len(panels) == 10
    for sheet in panels:
        rows = read_xlsx_sheet_rows(path, sheet)
        for row_number, source_id, label, name in owners.values():
            assert rows[row_number - 1][:4] == [source_id, "522", label, name]

    features: dict[tuple[str, str, str], dict[str, Any]] = {}
    lineage: list[dict[str, Any]] = []
    _merge_landclim_i_time_windows(
        features,
        path,
        value_group=group,
        bbox=(5, 49, 8, 55),
        country_boundaries=BOUNDARIES,
        lineage=lineage,
    )
    selected = [row for row in lineage if row["source_grid_id"] == "522"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == WORKBOOK_PINS[filename]
    for window in ("0-100", "100-350", "350-700"):
        for suffix in ("BPmeanLC", "BPSE"):
            assert all(
                value == "No data"
                for value in read_xlsx_sheet_rows(path, window + suffix)[168][4:]
            )
    assert len(selected) == 7
    assert sum(row["physical_cell"] == next(iter(owners)) for row in selected) == 2
    for row in selected:
        physical = row["physical_cell"]
        row_number, _, label, _ = owners[physical]
        feature = features[("897303", physical, row["window"])]
        assert physical_cell_key(feature["geometry"], source_label=label) == physical
        other_label = next(item[2] for key, item in owners.items() if key != physical)
        with pytest.raises(ValueError, match="disagrees with physical geometry"):
            physical_cell_key(feature["geometry"], source_label=other_label)
        for source, output in (
            ("mean", "reconstruction_values"),
            ("standard_error", "standard_errors"),
        ):
            locator = row[source]
            assert locator["row"] == row_number
            native = read_xlsx_sheet_rows(path, locator["sheet"])[row_number - 1]
            expected = {
                name: float(native[column - 1])
                for name, column in row[f"{source}_columns"].items()
            }
            assert feature["properties"][output][group] == expected
