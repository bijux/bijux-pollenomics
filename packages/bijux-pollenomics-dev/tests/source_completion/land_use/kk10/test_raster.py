"""Check native coordinate ownership in an independent raster interface."""

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.land_use.kk10 import raster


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
    monkeypatch.setattr(raster, "SOURCE_SHA256", raster.file_digest(source))
    values = sample(path)

    class Dataset:
        count, height, width = 7901, 2160, 4320

        def __enter__(self) -> "Dataset":
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def read(self, band: int, *, window: Any) -> np.ndarray:
            assert (int(window.col_off), int(window.row_off)) == (2208, 216)
            return values[{1: 0, 3951: 1, 7901: 2}[band]][::-1, :]

        def xy(self, row: int, col: int) -> tuple[float, float]:
            return float(col), float(row)

    monkeypatch.setattr(rasterio, "open", lambda _: Dataset())
    result = raster.compare_raster(source, path)
    assert result["values_compared"] == 217728
    assert result["times_bp"] == [8000, 4050, 100]
    sample(path, longitude_shift=1 / 24)
    with pytest.raises(ValueError, match="native five-minute centers"):
        raster.compare_raster(source, path)
    source.write_bytes(b"wrong source")
    with pytest.raises(ValueError, match="differs from"):
        raster.compare_raster(source, path)
