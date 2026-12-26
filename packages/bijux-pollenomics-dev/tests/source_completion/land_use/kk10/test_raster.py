"""Check native coordinate ownership in an independent raster interface."""

import hashlib
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.land_use.kk10 import native, raster


def sample(path: Path, longitude_shift: float = 0.0) -> np.ndarray:
    values = (
        np.arange(3 * 216 * 336, dtype=np.int32).reshape(3, 216, 336).astype(np.int16)
    )
    np.savez(
        path,
        latitude=-90 + (np.arange(1728, 1944) + 0.5) / 12,
        longitude=-180 + (np.arange(2208, 2544) + 0.5) / 12 + longitude_shift,
        time_bp=np.array([8000, 4050, 100]),
        land_use_packed=values,
    )
    return values


def test_native_coordinate_mapping_and_shift_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rasterio = pytest.importorskip("rasterio")
    path = tmp_path / "sample.npz"
    source = tmp_path / "source.nc"
    source.write_bytes(b"test source")
    monkeypatch.setattr(raster, "SOURCE_BYTES", source.stat().st_size)
    monkeypatch.setattr(
        raster, "SOURCE_SHA256", hashlib.sha256(source.read_bytes()).hexdigest()
    )
    values = sample(path)

    class Dataset:
        count, height, width = 7901, 2160, 4320

        def __enter__(self) -> "Dataset":
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def read(self, band: int, *, window: Any) -> np.ndarray:
            assert (int(window.col_off), int(window.row_off)) == (2208, 216)
            return cast(
                np.ndarray[Any, Any], values[{1: 0, 3951: 1, 7901: 2}[band]][::-1, :]
            )

        def xy(self, row: int, col: int) -> tuple[float, float]:
            return float(col), float(row)

    monkeypatch.setattr(rasterio, "open", lambda _: Dataset())
    result = raster.compare_raster(source, path)
    assert result["values_compared"] == 217728
    assert result["times_bp"] == [8000, 4050, 100]
    with monkeypatch.context() as foreign:
        foreign.setattr(native, "__file__", str(tmp_path / "native.py"))
        with pytest.raises(ValueError, match="different checkouts"):
            raster.compare_raster(source, path)
    sample(path, longitude_shift=1 / 24)
    with pytest.raises(ValueError, match="native five-minute centers"):
        raster.compare_raster(source, path)
    source.write_bytes(b"wrong source")
    with pytest.raises(ValueError, match="differs from"):
        raster.compare_raster(source, path)


def test_native_annual_label_windows_are_half_open_and_bounded() -> None:
    recent = raster.annual_indices(100, 350)
    older = raster.annual_indices(350, 700)
    assert len(recent) == 250 and len(older) == 350
    assert recent[0] == 7900 and recent[-1] == 7651
    assert older[0] == 7650 and older[-1] == 7301
    assert set(recent).isdisjoint(older)
    assert raster.annual_indices(8000, 8001) == [0]
    for lower, upper in ((0, 100), (100, 100), (7999, 8002)):
        with pytest.raises(ValueError, match="exceed"):
            raster.annual_indices(lower, upper)
    with pytest.raises(ValueError, match="integer"):
        raster.annual_indices(True, 350)


def test_window_compares_all_points_and_refuses_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    h5py = pytest.importorskip("h5py")
    rasterio = pytest.importorskip("rasterio")
    source = tmp_path / "native.nc"
    source.write_bytes(b"test source")
    monkeypatch.setattr(raster, "SOURCE_BYTES", source.stat().st_size)
    monkeypatch.setattr(
        raster, "SOURCE_SHA256", hashlib.sha256(source.read_bytes()).hexdigest()
    )
    values = np.arange(7901, dtype=np.int16) % 1000

    class Field:
        def __getitem__(self, key: Any) -> np.ndarray:
            return cast(np.ndarray[Any, Any], values[key[0]])

    class Native:
        def __enter__(self) -> "Native":
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def __getitem__(self, key: str) -> Any:
            return {
                "time": np.arange(8000, 99, -1),
                "lat": -90 + (np.arange(2160) + 0.5) / 12,
                "lon": -180 + (np.arange(4320) + 0.5) / 12,
                "land_use": Field(),
            }[key]

    class Dataset:
        count, height, width = 7901, 2160, 4320

        def __enter__(self) -> "Dataset":
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def read(self, bands: list[int], *, window: Any) -> np.ndarray:
            assert (int(window.col_off), int(window.row_off)) == (2376, 323)
            return cast(
                np.ndarray[Any, Any], values[np.asarray(bands) - 1].reshape(-1, 1, 1)
            )

    monkeypatch.setattr(h5py, "File", lambda *args: Native())
    monkeypatch.setattr(rasterio, "open", lambda _: Dataset())
    result = raster.compare_window_points(source, 1836, 2376, 100, 350)
    expected = values[np.asarray(raster.annual_indices(100, 350))]
    assert result["annual_points"] == 250
    assert result["packed_sum"] == int(expected.astype(np.int64).sum())
    values[7800] = -32768
    with pytest.raises(ValueError, match="missing or invalid"):
        raster.compare_window_points(source, 1836, 2376, 100, 350)
