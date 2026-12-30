"""Current map intake refuses unsupported Marquer site chronology claims."""

from __future__ import annotations

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.landclim.catalog import (
    LANDCLIM_DATASET_METADATA,
)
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
            {"label": "Dataset", "value": LANDCLIM_DATASET_METADATA["900966"]["label"]},
            {"label": "DOI", "value": LANDCLIM_DATASET_METADATA["900966"]["doi"]},
            {"label": "Country", "value": "Sweden"},
            {"label": "Grid group", "value": "GC1"},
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
        source_url=LANDCLIM_DATASET_METADATA["897303"]["doi"],
        temporal_semantics=landclim_site_temporal_semantics(
            dataset_id="897303",
            interval=(0, 11700),
            summary_label="0-11700 BP",
            provenance_locator="SiteData:Example",
        ),
        popup_rows=[
            {"label": "Dataset", "value": LANDCLIM_DATASET_METADATA["897303"]["label"]}
        ],
        record_count=25,
        time_start_bp=0,
        time_end_bp=11700,
        time_label="0-11700 BP",
    )
    assert build_external_point_layer(_collection(other))["count"] == 1


@pytest.mark.parametrize(
    "field",
    [
        "record_id",
        "layer_key",
        "source_url",
        "provenance_path",
        "locator",
        "popup_doi",
        "popup_dataset",
        "popup_country",
        "popup_grid",
    ],
)
@pytest.mark.parametrize("remove", [True, False])
def test_inconsistent_marquer_identity_is_refused(field: str, remove: bool) -> None:
    record = _site()
    semantics = record["temporal_semantics"]
    assert isinstance(semantics, dict)
    if field in {"record_id", "layer_key", "source_url"}:
        if remove:
            del record[field]
        else:
            record[field] = "other"
    elif field in {"provenance_path", "locator"}:
        key = "provenance_path" if field == "provenance_path" else "provenance_locator"
        if remove:
            del semantics[key]
        else:
            semantics[key] = "other"
    else:
        label = {
            "popup_doi": "DOI",
            "popup_dataset": "Dataset",
            "popup_country": "Country",
            "popup_grid": "Grid group",
        }[field]
        rows = record["popup_rows"]
        assert isinstance(rows, list)
        row = next(row for row in rows if row["label"] == label)
        if remove:
            rows.remove(row)
        else:
            row["value"] = "other"
    # A preceding valid feature supplies the layer identity even if this one does not.
    collection = _collection(_site())
    features = collection["features"]
    assert isinstance(features, list)
    features.extend(_collection(record)["features"])
    reason = r"layer identities|layer_key" if field == "layer_key" else "Marquer.*site"
    with pytest.raises(ValueError, match=reason):
        build_external_point_layer(collection)
