"""Current map intake refuses unsupported Marquer site chronology claims."""

from __future__ import annotations

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.landclim.sites import (
    landclim_site_temporal_semantics,
)
from bijux_pollenomics.reporting.context import build_external_point_layer


def _site() -> dict[str, object]:
    return {
        "source": "LandClim",
        "layer_key": "landclim-sites",
        "layer_label": "LandClim pollen sites",
        "record_id": "900966:GC1:Example",
        "name": "Example",
        "country": "Sweden",
        "source_url": "https://doi.org/10.1594/PANGAEA.900966",
        "record_count": 1,
        "time_start_bp": None,
        "time_end_bp": None,
        "time_mean_bp": None,
        "time_label": "",
        "temporal_semantics": landclim_site_temporal_semantics(
            dataset_id="900966",
            interval=None,
            summary_label="",
            provenance_locator="Metadata:Example",
        ),
        "popup_rows": [
            {"label": "Dataset", "value": "Marquer"},
            {"label": "Record count scope", "value": "One site metadata row"},
            {"label": "Sequence chronology", "value": "Not reported in site metadata"},
        ],
    }


def _collection(record: dict[str, object]) -> dict[str, object]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [18, 59]},
                "properties": record,
            }
        ],
    }


@pytest.mark.parametrize(
    "fault",
    [
        "bounds",
        "mean",
        "label",
        "count",
        "popup_windows",
        "semantic_bounds",
        "semantic_label",
        "source_locator",
        "owned_chronology",
    ],
)
def test_stale_or_conflicting_marquer_site_claims_are_refused(fault: str) -> None:
    record = _site()
    semantics = record["temporal_semantics"]
    assert isinstance(semantics, dict)
    if fault == "bounds":
        record.update(time_start_bp=0, time_end_bp=11700)
    elif fault == "mean":
        record["time_mean_bp"] = 5850
    elif fault == "label":
        record["time_label"] = "0-11700 BP"
    elif fault == "count":
        record["record_count"] = 25
    elif fault == "popup_windows":
        record["popup_rows"] = [
            *record["popup_rows"],
            {"label": "Time windows", "value": "25 windows across 0-11700 BP"},
        ]
    elif fault == "semantic_bounds":
        semantics.update(time_start_bp=0, time_end_bp=11700)
    elif fault == "semantic_label":
        semantics["original_labels"] = ["0-11700 BP"]
    elif fault == "source_locator":
        semantics["provenance_locator"] = "Metadata:Other"
    else:
        record["source_calendar_support"] = {"interval": [0, 11700]}
    with pytest.raises(ValueError, match="Marquer.*site"):
        build_external_point_layer(_collection(record))


def test_current_marquer_metadata_and_other_datasets_remain_supported() -> None:
    record = _site()
    layer = build_external_point_layer(_collection(record))
    assert layer["count"] == 1
    assert layer["features"][0]["time_label"] == ""
    other = deepcopy(record)
    other.update(
        record_id="897303:Example:59.000000:18.000000",
        record_count=25,
        time_start_bp=0,
        time_end_bp=11700,
        time_label="0-11700 BP",
    )
    assert build_external_point_layer(_collection(other))["count"] == 1
