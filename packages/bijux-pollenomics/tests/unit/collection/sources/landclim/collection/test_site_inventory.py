from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics.collection.sources.boundaries.review.loaders.landclim import (
    _load_landclim_points,
)
from bijux_pollenomics.collection.sources.landclim.collection import (
    materialize_landclim_site_inventory,
)
from bijux_pollenomics.reporting.map_document.temporal_admission import (
    feature_occurrence_intervals,
    feature_temporal_admission,
)

_ROOT = next(
    path
    for path in Path(__file__).resolve().parents
    if (path / "data" / "landclim" / "raw").is_dir()
)


def test_native_site_inventory_keeps_distinct_storasjo_source_rows(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    for subtree in ("landclim/raw", "boundaries/raw"):
        shutil.copytree(_ROOT / "data" / subtree, data / subtree)
    _, geojson, review = materialize_landclim_site_inventory(data)
    payload = json.loads(geojson.read_bytes())
    assert len(payload["features"]) == 492
    sites = [
        feature["properties"]
        for feature in payload["features"]
        if feature["properties"]["record_id"].startswith("897303:Storasjö:")
    ]
    sites.sort(key=lambda row: row["time_end_bp"])
    assert [site["time_end_bp"] for site in sites] == [700, 6200]
    for site, physical_row in zip(sites, (145, 146), strict=True):
        owners = site["source_record"]["landclim_workbook_rows"]
        assert [(owner["sheet"], owner["row"]) for owner in owners] == [
            ("SiteData", physical_row),
            ("Site Data", physical_row),
        ]
        assert feature_temporal_admission(site) == ("contextual", None)
        assert feature_occurrence_intervals(site) == ()
    assert [
        window["source_label"]
        for window in sites[1]["source_record"]["landclim_marked_windows"]
    ] == [
        "0-100 cal BP",
        "100-350 cal BP",
        "350-700 cal BP",
        "2700-3200 cal BP",
        "5700-6200 cal BP",
    ]
    dispositions = json.loads(review.read_bytes())["coordinate_dispositions"]
    assert Counter(item["disposition"] for item in dispositions) == {
        "outside_declared_bbox": 12,
        "refused_invalid_coordinates": 6,
    }
    family, points, _ = _load_landclim_points(tmp_path)
    assert family == "landclim" and len(points) == 492

    sites[0]["source_record"]["landclim_workbook_rows"][0]["row"] = 146
    geojson.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="differs from its source rows"):
        _load_landclim_points(tmp_path)
