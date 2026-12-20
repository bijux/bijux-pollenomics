"""Check source-bound site claims without asserting a physical core match."""

from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.source_completion.swedish_site_identity import distance_km

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_correspondence import (
    SOURCES,
    inspect,
)

ROOT = Path(__file__).resolve().parents[5]


def test_retained_site_coordinates_and_unresolved_cores() -> None:
    result = inspect(ROOT)
    dags, gill = result["sites"]["DAG"], result["sites"]["GIL"]
    assert dags["point_lon_lat"] == ["14.70652", "58.32288"]
    assert dags["landclim"]["point_lon_lat"] == ["14.7", "58"]
    assert dags["collection_unit_id"] == 3884
    assert dags["collection_date"] == "1980-11-01"
    assert dags["point_crs"] == "EPSG:4326"
    assert dags["landclim"]["datum"] == "WGS84"
    assert dags["landclim"]["restriction_label"] == "NR"
    assert gill["point_lon_lat"] == ["15.83333", "60.08333"]
    assert gill["landclim"]["point_lon_lat"][0] == "15.083333"
    assert gill["collection_unit_id"] == 39235
    assert gill["collection_date"] == "2001-04-01"
    assert gill["point_crs"] == "EPSG:4326"
    assert gill["landclim"]["datum"] == "WGS84"
    assert gill["landclim"]["restriction_label"] == "R"
    assert all(site["collection_gps"]["latitude"] is None for site in (dags, gill))
    for site, expected in ((dags, 35.904704), (gill, 41.592679)):
        native = (float(site["point_lon_lat"][0]), float(site["point_lon_lat"][1]))
        published = (
            float(site["landclim"]["point_lon_lat"][0]),
            float(site["landclim"]["point_lon_lat"][1]),
        )
        assert distance_km(native, published) == pytest.approx(expected, abs=1e-6)
    assert distance_km((14.7, 58.325), (14.70652, 58.32288)) == pytest.approx(
        0.44778, abs=1e-5
    )
    assert result["physical_core_crosswalk"] == "not_established"


@pytest.mark.parametrize("changed", tuple(SOURCES))
def test_changed_source_is_refused(tmp_path: Path, changed: str) -> None:
    for name in SOURCES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name == changed:
            target.write_bytes((ROOT / name).read_bytes() + b" ")
        else:
            shutil.copyfile(ROOT / name, target)
    with pytest.raises(ValueError, match="Source identity differs"):
        inspect(tmp_path)
