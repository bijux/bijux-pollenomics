"""Verify the original KK10 source and inspect a bounded Nordic sample."""

from __future__ import annotations

import argparse
from contextlib import suppress
from fractions import Fraction
import hashlib
from importlib import import_module
import json
import os
from pathlib import Path

import numpy as np

from bijux_pollenomics.collection.sources.kk10.authority import (
    SOURCE_BYTES,
    SOURCE_DOI,
    SOURCE_LICENSE,
    SOURCE_SHA256,
    SOURCE_URL,
)


def validate_axes(
    lat: np.ndarray, lon: np.ndarray, bp: np.ndarray, year: np.ndarray
) -> None:
    """Require the original global centers and the entire annual time axis."""
    if (len(lat), len(lon), len(bp), len(year)) != (2160, 4320, 7901, 7901):
        raise ValueError("KK10 axis lengths do not match the native source")
    np.testing.assert_allclose(
        lat, -90 + (np.arange(2160) + 0.5) / 12, rtol=0, atol=1e-11
    )
    np.testing.assert_allclose(
        lon, -180 + (np.arange(4320) + 0.5) / 12, rtol=0, atol=1e-11
    )
    np.testing.assert_array_equal(bp, np.arange(8000, 99, -1))
    np.testing.assert_array_equal(year, np.r_[np.arange(-6051, 0), np.arange(1, 1851)])


def file_digest(path: Path) -> str:
    """Digest source bytes without reading the file into memory."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def decode_packed(values: np.ndarray, unit: str) -> np.ma.MaskedArray:
    """Decode source integers once, preserving the fill mask before scaling."""
    if unit != "fraction" or values.dtype != np.dtype("int16"):
        raise ValueError("KK10 packed values require int16 and fraction units")
    masked = values == -32768
    valid = values[~masked]
    if valid.size and (valid.min() < 0 or valid.max() > 10000):
        raise ValueError("KK10 packed values exceed the admitted source domain")
    decoded = values.astype(np.float32) * np.float32(0.0001)
    return np.ma.array(decoded, mask=masked)


def coastal_denominator_sensitivity(
    total: Fraction, land: Fraction, use: Fraction
) -> tuple[Fraction, Fraction, bool]:
    """Contrast whole-cell and land-only interpretations without selecting either."""
    if not all(type(value) is Fraction for value in (total, land, use)):
        raise ValueError("Areas and use must be exact fractions")
    if total <= 0 or not 0 <= land <= total or not 0 <= use <= 1:
        raise ValueError("Coastal inputs exceed their physical domains")
    return total * use, land * use, total * use > land


def read_chunked(
    variable: object,
    time_index: int,
    rows: slice,
    cols: slice,
    *,
    reverse: bool = False,
) -> np.ndarray:
    """Read every requested row once, independent of chunk traversal order."""
    if (
        rows.start is None
        or rows.stop is None
        or cols.start is None
        or cols.stop is None
    ):
        raise ValueError("Bounded explicit slice endpoints are required")
    if rows.step not in (None, 1) or cols.step not in (None, 1):
        raise ValueError("Strided reads are not supported")
    if (
        rows.start < 0
        or cols.start < 0
        or rows.stop <= rows.start
        or cols.stop <= cols.start
    ):
        raise ValueError("Slice bounds must be nonnegative and nonempty")
    result = np.empty((rows.stop - rows.start, cols.stop - cols.start), dtype=np.int16)
    chunks = list(range(rows.start, rows.stop, 32))
    for start in reversed(chunks) if reverse else chunks:
        stop = min(start + 32, rows.stop)
        result[start - rows.start : stop - rows.start] = variable[
            time_index, start:stop, cols
        ]  # type: ignore[index]
    return result


def inspect_source(path: Path, sample_output: Path | None = None) -> dict[str, object]:
    """Cross-check bounded native source samples using two reader interfaces.

    Both interfaces use HDF5 internally. The pre/post hash detects changes but
    does not constitute an atomic snapshot or exclude an intervening ABA swap.
    """
    if path.stat().st_size != SOURCE_BYTES or file_digest(path) != SOURCE_SHA256:
        raise ValueError(
            "KK10 source size or digest does not match the admitted source"
        )
    try:
        h5py = import_module("h5py")
        netCDF4 = import_module("netCDF4")
    except ImportError as exc:
        raise RuntimeError(
            "KK10 inspection requires h5py and netCDF4 in the reader environment"
        ) from exc
    owner = Path(__file__).resolve()
    owner_hash = file_digest(owner)
    records = []
    slabs = []
    with h5py.File(path, "r") as h5, netCDF4.Dataset(path) as nc:
        axes = {
            name: np.asarray(h5[name][:]) for name in ("lat", "lon", "time", "year")
        }
        for name, values in axes.items():
            np.testing.assert_array_equal(values, nc.variables[name][:])
        validate_axes(axes["lat"], axes["lon"], axes["time"], axes["year"])
        raw = h5["land_use"]
        if raw.shape != (7901, 2160, 4320) or raw.dtype != np.dtype("int16"):
            raise ValueError("KK10 variable layout changed")
        if int(raw.attrs["_FillValue"][0]) != -32768 or not np.array_equal(
            raw.attrs["valid_range"], [0, 10000]
        ):
            raise ValueError("KK10 fill or packed valid range changed")
        if raw.attrs["units"] != b"fraction":
            raise ValueError(
                "KK10 units must be the source fraction of total grid cell"
            )
        scale, offset = raw.attrs["scale_factor"][0], raw.attrs["add_offset"][0]
        if scale != np.float32(0.0001) or offset != np.float32(0):
            raise ValueError("KK10 packing attributes changed")
        lat, lon = axes["lat"], axes["lon"]
        li = np.where((lat >= 54) & (lat <= 72))[0]
        lj = np.where((lon >= 4) & (lon <= 32))[0]
        rows, cols = slice(li[0], li[-1] + 1), slice(lj[0], lj[-1] + 1)
        var = nc.variables["land_use"]
        for ti in (0, 3950, 7900):
            var.set_auto_maskandscale(False)
            slab = read_chunked(raw, ti, rows, cols)
            np.testing.assert_array_equal(
                slab, read_chunked(raw, ti, rows, cols, reverse=True)
            )
            np.testing.assert_array_equal(slab, var[ti, rows, cols])
            for i, j in (
                (0, 0),
                (0, -1),
                (-1, 0),
                (-1, -1),
                (len(li) // 2, len(lj) // 2),
            ):
                if int(slab[i, j]) != int(var[ti, li[i], lj[j]]):
                    raise ValueError("KK10 slab and independent scalar disagree")
            mask = slab == -32768
            valid = slab[~mask]
            if valid.size and (int(valid.min()) < 0 or int(valid.max()) > 10000):
                raise ValueError("KK10 decoded domain exceeds source packed bounds")
            var.set_auto_maskandscale(True)
            decoded = np.ma.asarray(var[ti, rows, cols])
            np.testing.assert_array_equal(np.ma.getmaskarray(decoded), mask)
            np.testing.assert_array_equal(
                decoded.data[~mask], valid.astype(np.float32) * scale + offset
            )
            independent_decode = decode_packed(slab, "fraction")
            np.testing.assert_array_equal(np.ma.getmaskarray(independent_decode), mask)
            np.testing.assert_array_equal(
                independent_decode.data[~mask], decoded.data[~mask]
            )
            slabs.append(slab)
            records.append(
                {
                    "time_bp": int(axes["time"][ti]),
                    "fill_count": int(mask.sum()),
                    "packed_min": int(valid.min()) if valid.size else None,
                    "packed_max": int(valid.max()) if valid.size else None,
                    "packed_slab_sha256": hashlib.sha256(
                        slab.astype("<i2").tobytes()
                    ).hexdigest(),
                }
            )
    if file_digest(path) != SOURCE_SHA256:
        raise ValueError("KK10 source changed during inspection")
    if file_digest(owner) != owner_hash:
        raise ValueError("KK10 reader changed during inspection")
    sample_digest = None
    if sample_output is not None:
        sample_output.parent.mkdir(parents=True, exist_ok=True)
        with sample_output.open("xb") as stream:
            np.savez_compressed(
                stream,
                land_use_packed=np.stack(slabs),
                latitude=lat[li],
                longitude=lon[lj],
                time_bp=axes["time"][[0, 3950, 7900]],
                fill_value=np.int16(-32768),
                scale_factor=scale,
                add_offset=offset,
            )
        sample_digest = file_digest(sample_output)
    return {
        "sample_sha256": sample_digest,
        "reader": {
            "owner_sha256": owner_hash,
            "numpy_version": np.__version__,
            "h5py_version": h5py.__version__,
            "netcdf4_version": netCDF4.__version__,
        },
        "source": {
            "url": SOURCE_URL,
            "doi": SOURCE_DOI,
            "license": SOURCE_LICENSE,
            "sha256": SOURCE_SHA256,
            "bytes": SOURCE_BYTES,
        },
        "axes": {
            "latitude": 2160,
            "longitude": 4320,
            "annual_bp_first": 8000,
            "annual_bp_last": 100,
            "years": 7901,
            "latitude_intervals_per_180_degrees": 180 * 60 // 5,
            "catalogue_latitude_intervals": 2180,
            "catalogue_latitude_span_arcminutes_at_five_minute_spacing": 2180 * 5,
            "catalogue_discrepancy": "The source catalogue's stated 2180 intervals would span 181 degrees 40 minutes at five-minute spacing; its wording's origin is unverified.",
        },
        "nordic_bounds_centers": [
            float(lat[li[0]]),
            float(lat[li[-1]]),
            float(lon[lj[0]]),
            float(lon[lj[-1]]),
        ],
        "packing": {
            "fill": -32768,
            "scale_float32": float(scale),
            "offset_float32": float(offset),
        },
        "coastal_support": {
            "state": "unresolved",
            "reason": "The source supplies no separately identified coastal land mask in this inspection.",
            "fill_semantics": "Source fill remains missing; it is not classified as open water.",
            "denominator": "PANGAEA describes land_use as the total fraction of each full 5-minute grid cell under any land use.",
        },
        "samples": records,
        "limitations": [
            "Readers share HDF5 storage",
            "Coastal land denominator is not established",
            "Source identity checks are not atomic",
            "No later scenario variants are admitted",
        ],
    }


def publish(source: Path, destination: Path) -> None:
    """Write a fresh bundle; only an atomic receipt marks a complete bundle.

    An uncatchable interruption can leave the owned directory behind, but
    without receipt.json it must be treated as incomplete.
    """
    destination.mkdir(parents=True, exist_ok=False)
    try:
        result = inspect_source(source, destination / "sample.npz")
        pending = destination / ".receipt.pending"
        with pending.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(pending, destination / "receipt.json")
    except BaseException:
        for name in ("sample.npz", ".receipt.pending"):
            (destination / name).unlink(missing_ok=True)
        with suppress(OSError):
            destination.rmdir()
        raise


def main() -> None:
    """Write a reproducible source-qualified evidence bundle."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    publish(args.source, args.output)


if __name__ == "__main__":
    main()
