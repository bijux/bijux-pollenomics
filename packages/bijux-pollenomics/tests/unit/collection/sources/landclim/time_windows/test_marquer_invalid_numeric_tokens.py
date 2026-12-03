"""Malformed Marquer workbook values cannot masquerade as missing taxa."""

from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics.collection.sources.landclim.time_windows.marquer import (
    _merge_marquer_time_windows,
)
from tests.support.geography import NORDIC_TEST_BBOX, SWEDEN_BOUNDARIES
from tests.support.workbooks import write_xlsx


def _read(path: Path, mean: str, error: str, *, latitude: str = "59.5") -> dict:
    write_xlsx(
        path,
        {
            "Code time windows": [["Time", "Code"], ["0-100", "1"]],
            "Metadata": [
                ["Grid", "Label", "Type", "Latitude", "Longitude"],
                ["GC1", "Site", "Lake", latitude, "17.5"],
            ],
            "REVEALS 36GCs": [["", "Picea", "Pinus"], ["GC1-1", mean, "0.75"]],
            "SE_REVEALS 36GCs": [["", "Picea", "Pinus"], ["GC1-1", error, "0.08"]],
        },
    )
    features: dict = {("prior", "cell", "window"): {"sentinel": ["unchanged"]}}
    try:
        _merge_marquer_time_windows(
            features,
            path,
            bbox=NORDIC_TEST_BBOX,
            country_boundaries=cast(dict[str, dict[str, object]], SWEDEN_BOUNDARIES),
        )
    except ValueError:
        assert features == {("prior", "cell", "window"): {"sentinel": ["unchanged"]}}
        raise
    return features


@pytest.mark.parametrize(
    "token", ["bad-value", "n/a", "NaN", "Infinity", "NULL", "none"]
)
@pytest.mark.parametrize("kind", ["mean", "error", "both"])
def test_bad_selected_token_refuses_without_replacing_prior_features(
    tmp_path: Path, token: str, kind: str
) -> None:
    mean = token if kind in {"mean", "both"} else "0.25"
    error = token if kind in {"error", "both"} else "0.01"
    with pytest.raises(ValueError, match="invalid"):
        _read(tmp_path / "source.xlsx", mean, error)


@pytest.mark.parametrize(
    "token", ["", "No data", "  No data  ", "null", "None", " null ", " None "]
)
def test_legacy_optional_text_omissions_remain_omitted(
    tmp_path: Path, token: str
) -> None:
    features = _read(tmp_path / "source.xlsx", token, token)
    properties = features[("900966", "GC1", "0-100 BP")]["properties"]
    assert properties["reconstruction_values"] == {"Pinus": 0.75}
    assert properties["standard_errors"] == {"Pinus": 0.08}


def test_outside_bbox_mean_not_read_but_error_is_preparsed(tmp_path: Path) -> None:
    features = _read(tmp_path / "mean.xlsx", "bad-value", "0.01", latitude="0.5")
    assert set(features) == {("prior", "cell", "window")}
    with pytest.raises(ValueError, match="invalid"):
        _read(tmp_path / "error.xlsx", "0.25", "bad-value", latitude="0.5")


def test_later_invalid_mean_does_not_publish_earlier_valid_row(tmp_path: Path) -> None:
    path = tmp_path / "later-invalid.xlsx"
    write_xlsx(
        path,
        {
            "Code time windows": [["Time", "Code"], ["0-100", "1"], ["100-200", "2"]],
            "Metadata": [
                ["Grid", "Label", "Type", "Latitude", "Longitude"],
                ["GC1", "Site", "Lake", "59.5", "17.5"],
            ],
            "REVEALS 36GCs": [["", "Picea"], ["GC1-1", "0.25"], ["GC1-2", "bad-value"]],
            "SE_REVEALS 36GCs": [["", "Picea"], ["GC1-1", "0.01"], ["GC1-2", "0.01"]],
        },
    )
    features: dict = {("prior", "cell", "window"): {"sentinel": ["unchanged"]}}
    with pytest.raises(ValueError, match="invalid"):
        _merge_marquer_time_windows(
            features,
            path,
            bbox=NORDIC_TEST_BBOX,
            country_boundaries=cast(dict[str, dict[str, object]], SWEDEN_BOUNDARIES),
        )
    assert features == {("prior", "cell", "window"): {"sentinel": ["unchanged"]}}
