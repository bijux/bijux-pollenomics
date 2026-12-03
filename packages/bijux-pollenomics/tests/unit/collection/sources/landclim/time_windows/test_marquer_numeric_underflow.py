"""Marquer source numerics retain zero and refuse underflow on parsed rows."""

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
    features: dict = {}
    _merge_marquer_time_windows(
        features,
        path,
        bbox=NORDIC_TEST_BBOX,
        country_boundaries=cast(dict[str, dict[str, object]], SWEDEN_BOUNDARIES),
    )
    return features


@pytest.mark.parametrize("token", ["1e-400", "-1e-400", "١e-٤٠٠"])
@pytest.mark.parametrize("kind", ["mean", "error"])
def test_selected_nonzero_source_underflow_refuses(
    tmp_path: Path, token: str, kind: str
) -> None:
    mean, error = (token, "0.01") if kind == "mean" else ("0.25", token)
    with pytest.raises(ValueError, match="underflow"):
        _read(tmp_path / "source.xlsx", mean, error)


@pytest.mark.parametrize("token", ["0", "-0e-9999999999999", "5e-324", "", "No data"])
def test_true_zero_subnormal_and_missing_are_preserved(
    tmp_path: Path, token: str
) -> None:
    features = _read(tmp_path / "source.xlsx", token, token)
    props = features[("900966", "GC1", "0-100 BP")]["properties"]
    for field in ("reconstruction_values", "standard_errors"):
        if token in {"", "No data"}:
            assert "Picea" not in props[field]
        else:
            assert props[field]["Picea"] == float(token)


def test_outside_bbox_mean_is_not_parsed_but_error_is_preparsed(tmp_path: Path) -> None:
    assert _read(tmp_path / "outside-mean.xlsx", "1e-400", "0.01", latitude="0.5") == {}
    with pytest.raises(ValueError, match="underflow"):
        _read(tmp_path / "outside-error.xlsx", "0.25", "-1e-400", latitude="0.5")


def test_representable_negative_mean_and_negative_error_keep_existing_policy(
    tmp_path: Path,
) -> None:
    features = _read(tmp_path / "negative-mean.xlsx", "-5e-324", "5e-324")
    props = features[("900966", "GC1", "0-100 BP")]["properties"]
    assert props["reconstruction_values"]["Picea"] == -5e-324
    assert props["standard_errors"]["Picea"] == 5e-324
    with pytest.raises(ValueError, match="values are invalid"):
        _read(tmp_path / "negative-error.xlsx", "0", "-5e-324")
