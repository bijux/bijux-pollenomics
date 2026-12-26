"""Compare bounded KK10 cells with GDAL's independent raster interface."""

from __future__ import annotations

import argparse
from importlib import import_module
import json
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics.collection.sources.kk10.authority import (
    SOURCE_BYTES,
    SOURCE_SHA256,
)

from . import native
from .native import file_digest


def annual_indices(lower_bp: int, upper_bp: int) -> list[int]:
    """Map half-open BP labels to native annual indices without interpolation."""
    if type(lower_bp) is not int or type(upper_bp) is not int:
        raise ValueError("Window endpoints must be integer BP labels")
    if not 100 <= lower_bp < upper_bp <= 8001:
        raise ValueError("The requested labels exceed the native annual axis")
    return [8000 - bp for bp in range(lower_bp, upper_bp)]


def compare_window_points(
    source: Path, native_row: int, native_col: int, lower_bp: int, upper_bp: int
) -> dict[str, Any]:
    """Compare annual point values at one native cell across both readers.

    Equal weighting is a declared summary of source labels, not proof that
    point values are annual interval means or measurements.
    """
    try:
        h5py = import_module("h5py")
        rasterio = import_module("rasterio")
        Window = import_module("rasterio.windows").Window
    except ImportError as exc:
        raise RuntimeError("Window comparison requires h5py and rasterio") from exc
    indices = annual_indices(lower_bp, upper_bp)
    if type(native_row) is not int or type(native_col) is not int:
        raise ValueError("Native indices must be integers")
    if not 0 <= native_row < 2160 or not 0 <= native_col < 4320:
        raise ValueError("Native indices exceed the source grid")
    if source.stat().st_size != SOURCE_BYTES or file_digest(source) != SOURCE_SHA256:
        raise ValueError("Window source differs from the identified native KK10 file")
    owner = Path(__file__).resolve()
    owner_sha256 = file_digest(owner)
    native_owner = Path(native.__file__).resolve()
    if native_owner != owner.with_name("native.py"):
        raise ValueError("Native reader and raster owner come from different checkouts")
    native_owner_sha256 = file_digest(native_owner)
    with h5py.File(source, "r") as source_file:
        times = np.asarray(source_file["time"][:])
        if not np.array_equal(times, np.arange(8000, 99, -1)):
            raise ValueError("Native annual time axis differs")
        latitude = float(source_file["lat"][native_row])
        longitude = float(source_file["lon"][native_col])
        if (
            abs(latitude - (-90 + (native_row + 0.5) / 12)) > 1e-11
            or abs(longitude - (-180 + (native_col + 0.5) / 12)) > 1e-11
        ):
            raise ValueError("Selected coordinates differ from the native cell centers")
        lo, hi = min(indices), max(indices) + 1
        expected = np.asarray(source_file["land_use"][lo:hi, native_row, native_col])[
            ::-1
        ]
        with rasterio.open(f"netcdf:{source}:land_use") as raster:
            if (raster.count, raster.height, raster.width) != (7901, 2160, 4320):
                raise ValueError("Raster dimensions differ from the native source")
            observed = raster.read(
                [index + 1 for index in indices],
                window=Window(native_col, 2159 - native_row, 1, 1),
            ).reshape(-1)
    if not np.array_equal(expected, observed):
        raise ValueError("Annual raster and native values differ")
    if np.any(expected == -32768) or np.any(expected < 0) or np.any(expected > 10000):
        raise ValueError("Window has missing or invalid source points")
    if file_digest(source) != SOURCE_SHA256:
        raise ValueError("Window source changed during comparison")
    if (
        file_digest(owner) != owner_sha256
        or file_digest(native_owner) != native_owner_sha256
    ):
        raise ValueError("Window comparison owner changed during inspection")
    return {
        "window_bp_half_open": [lower_bp, upper_bp],
        "native_index": [native_row, native_col],
        "native_center_lon_lat": [longitude, latitude],
        "source_sha256": SOURCE_SHA256,
        "reader_owner_sha256": owner_sha256,
        "native_owner_sha256": native_owner_sha256,
        "gdal_version": rasterio.__gdal_version__,
        "rasterio_version": rasterio.__version__,
        "annual_points": len(indices),
        "packed_sum": int(expected.astype(np.int64).sum()),
        "mean_fraction": float(
            expected.astype(np.float64).mean() * float(np.float32(0.0001))
        ),
        "interpretation": "Equal-weight mean of annual point labels; no interpolation or temporal uncertainty model.",
    }


def compare_raster(source: Path, sample: Path) -> dict[str, Any]:
    """Compare native-coordinate slab values, retaining GDAL's axis discrepancy.

    Rasterio/GDAL and netCDF4 may share lower-level NetCDF/HDF5 libraries.
    This comparison does not validate the source's scientific model or land mask.
    """
    try:
        rasterio = import_module("rasterio")
        Window = import_module("rasterio.windows").Window
    except ImportError as exc:
        raise RuntimeError("Raster comparison requires the rasterio reader") from exc

    if source.stat().st_size != SOURCE_BYTES or file_digest(source) != SOURCE_SHA256:
        raise ValueError("Raster source differs from the identified native KK10 file")
    owner = Path(__file__).resolve()
    owner_hash = file_digest(owner)
    native_owner = Path(native.__file__).resolve()
    if native_owner != owner.with_name("native.py"):
        raise ValueError("Native reader and raster owner come from different checkouts")
    native_owner_hash = file_digest(native_owner)
    sample_hash = file_digest(sample)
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
            if (
                file_digest(owner) != owner_hash
                or file_digest(native_owner) != native_owner_hash
                or file_digest(sample) != sample_hash
            ):
                raise ValueError("Raster owner or sample changed during the comparison")
            return {
                "source_sha256": SOURCE_SHA256,
                "sample_sha256": sample_hash,
                "reader_owner_sha256": owner_hash,
                "native_owner_sha256": native_owner_hash,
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
    parser.add_argument("--sample", type=Path)
    parser.add_argument("--window", type=int, nargs=2, metavar=("LOWER_BP", "UPPER_BP"))
    parser.add_argument("--row", type=int)
    parser.add_argument("--column", type=int)
    args = parser.parse_args()
    if (
        args.sample is not None
        and args.window is None
        and args.row is None
        and args.column is None
    ):
        result = compare_raster(args.source, args.sample)
    elif (
        args.sample is None
        and args.window is not None
        and args.row is not None
        and args.column is not None
    ):
        result = compare_window_points(args.source, args.row, args.column, *args.window)
    else:
        parser.error("Supply either --sample or --window with --row and --column")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
