"""Compare bounded KK10 cells with GDAL's independent raster interface."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics.collection.sources.kk10.authority import (
    SOURCE_BYTES,
    SOURCE_SHA256,
)

from .native import file_digest


def compare_raster(source: Path, sample: Path) -> dict[str, Any]:
    """Compare native-coordinate slab values, retaining GDAL's axis discrepancy.

    Rasterio/GDAL and netCDF4 may share lower-level NetCDF/HDF5 libraries.
    This comparison does not validate the source's scientific model or land mask.
    """
    try:
        import rasterio
        from rasterio.windows import Window
    except ImportError as exc:
        raise RuntimeError("Raster comparison requires the rasterio reader") from exc

    if source.stat().st_size != SOURCE_BYTES or file_digest(source) != SOURCE_SHA256:
        raise ValueError("Raster source differs from the identified native KK10 file")
    with np.load(sample, allow_pickle=False) as saved:
        lat = np.asarray(saved["latitude"])
        lon = np.asarray(saved["longitude"])
        packed = np.asarray(saved["land_use_packed"])
        times = np.asarray(saved["time_bp"])
        if packed.shape != (3, 216, 336) or not np.array_equal(
            times, [8000, 4050, 100]
        ):
            raise ValueError(
                "Sample shape or time support differs from the native case"
            )
        lat_i = np.rint((lat + 90) * 12 - 0.5).astype(int)
        lon_i = np.rint((lon + 180) * 12 - 0.5).astype(int)
        if not np.allclose(
            lat, -90 + (lat_i + 0.5) / 12, atol=1e-11, rtol=0
        ) or not np.allclose(lon, -180 + (lon_i + 0.5) / 12, atol=1e-11, rtol=0):
            raise ValueError("Sample coordinates are not native five-minute centers")
        if not np.array_equal(np.diff(lat_i), np.ones(215)) or not np.array_equal(
            np.diff(lon_i), np.ones(335)
        ):
            raise ValueError("Sample axes are not contiguous and ascending")
        with rasterio.open(f"netcdf:{source}:land_use") as dataset:
            if (dataset.count, dataset.height, dataset.width) != (7901, 2160, 4320):
                raise ValueError("Raster dimensions differ from the native source")
            for offset, source_index in enumerate((0, 3950, 7900)):
                window = Window(
                    int(lon_i[0]), 2159 - int(lat_i[-1]), len(lon), len(lat)
                )
                raster = dataset.read(source_index + 1, window=window)
                if not np.array_equal(raster[::-1, :], packed[offset]):
                    raise ValueError("Raster and native packed values differ")
            x, y = dataset.xy(2159 - int(lat_i[0]), int(lon_i[0]))
            if file_digest(source) != SOURCE_SHA256:
                raise ValueError("Raster source changed during the comparison")
            return {
                "gdal_version": rasterio.__gdal_version__,
                "rasterio_version": rasterio.__version__,
                "values_compared": int(packed.size),
                "times_bp": times.tolist(),
                "native_southwest_center": [float(lon[0]), float(lat[0])],
                "gdal_inferred_southwest_center": [float(x), float(y)],
                "coordinate_limitation": "Native axes, not the differing inferred GDAL affine, determine membership.",
                "independence_limit": "Reader interfaces can share NetCDF/HDF5 dependencies; source truth and coastal land masks remain unvalidated.",
            }


def main() -> None:
    """Print a reproducible bounded raster comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--sample", required=True, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(compare_raster(args.source, args.sample), indent=2, sort_keys=True)
    )


if __name__ == "__main__":
    main()
