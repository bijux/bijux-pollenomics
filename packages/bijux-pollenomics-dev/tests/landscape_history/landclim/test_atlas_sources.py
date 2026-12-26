"""Source admission for the independent Swedish atlas evidence frames."""

from collections import Counter
import hashlib
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.atlas_sources import (
    _native_pollen_geography,
    _read_locked,
    source_frames,
)


def test_retained_frames_keep_locations_values_and_denominators_distinct() -> None:
    result = source_frames(Path(__file__).resolve().parents[5])
    rows = result["grid_rows"]
    assert len(rows) == 650
    assert len({row["grid_id"] for row in rows}) == 26
    assert Counter(row["status"] for row in rows) == {
        "eligible": 567,
        "no_data": 82,
        "invalid": 1,
    }
    assert any(row["grid_id"] == "1436" for row in rows)
    invalid = next(
        row for row in rows if row["grid_id"] == "1336" and row["younger_bp"] == "350"
    )
    assert invalid["status"] == "invalid" and invalid["source_OL"] == ""
    zero = next(
        row for row in rows if row["grid_id"] == "1436" and row["younger_bp"] == "0"
    )
    assert zero["status"] == "eligible" and float(zero["source_AL"]) == 0
    site = result["site"]
    assert site["id"] == "937075:KAS"
    assert site["source_grid_label"] not in {row["grid_id"] for row in rows}
    assert site["local_estimate"] == "unavailable"
    assert result["holdout"]["sites"] == 3
    assert result["holdout"]["selected_samples"] == 228
    assert result["holdout"]["predicted_site_bins"] == "51"
    assert result["holdout"]["candidate_site_bins"] == "54"


def test_changed_source_bytes_are_refused(tmp_path: Path) -> None:
    source = tmp_path / "source.csv"
    source.write_text("expected\n", encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert _read_locked(tmp_path, "source.csv", digest) == b"expected\n"
    source.write_text("changed\n", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from their authority"):
        _read_locked(tmp_path, "source.csv", digest)


def test_native_pollen_site_rejects_shifted_or_other_provider_identity() -> None:
    from copy import deepcopy
    import json

    site: dict[str, Any] = {
        "siteid": 28872,
        "sitename": "Bökesjön",
        "geopolitical": ["Sweden", "Skåne"],
        "geography": json.dumps(
            {
                "type": "Point",
                "crs": {"properties": {"name": "EPSG:4326"}},
                "coordinates": [13.4375, 55.57556],
            }
        ),
    }
    source: dict[str, Any] = {"rows": [{"site": site}]}
    assert _native_pollen_geography(source) == [13.4375, 55.57556]
    shifted = deepcopy(source)
    geo = json.loads(shifted["rows"][0]["site"]["geography"])
    geo["coordinates"][0] = 13.45
    shifted["rows"][0]["site"]["geography"] = json.dumps(geo)
    with pytest.raises(ValueError, match="geography differs"):
        _native_pollen_geography(shifted)
    wrong_id = deepcopy(source)
    wrong_id["rows"][0]["site"]["siteid"] = 28873
    with pytest.raises(ValueError, match="identity"):
        _native_pollen_geography(wrong_id)
