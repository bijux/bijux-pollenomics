"""Scan admitted native KK10 support over published Swedish grid windows."""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
from importlib import import_module
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

from bijux_pollenomics.collection.sources.kk10.authority import (
    SOURCE_BYTES,
    SOURCE_SHA256,
)
from bijux_pollenomics_dev.landscape_history.landclim import inputs, spatial_support

from . import temporal_inventory
from .kk10 import native

_SELF = "bijux_pollenomics_dev.source_completion.land_use.native_window_support"
_SPATIAL = Path(
    "reports/science/swedish-landscape-history/spatial-support/evidence.json"
)
_SPATIAL_SHA = "440855ac9bef6ed576cb201cb57af59f145de342a442bdcf936529e4410ee49e"
_SAMPLE = Path(
    "reports/science/swedish-landscape-history/kk10-native/nordic-sample.npz"
)


def _hash(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Native input or retained receipt is unavailable")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verify_input_hashes(root: Path, hashes: dict[str, str]) -> None:
    """Refuse source or calculation-owner changes across a native scan."""
    for relative, expected in hashes.items():
        path = root / relative
        if not path.resolve().is_relative_to(root) or _hash(path) != expected:
            raise ValueError(f"Native scan input changed: {relative}")


def _owners(root: Path) -> dict[str, str]:
    modules = [
        (_SELF, sys.modules[__name__]),
        (native.__name__, native),
        (inputs.__name__, inputs),
        (spatial_support.__name__, spatial_support),
        (temporal_inventory.__name__, temporal_inventory),
    ]
    result = {}
    for name, module in modules:
        path = (
            root
            / "packages/bijux-pollenomics-dev/src"
            / (name.replace(".", "/") + ".py")
        )
        if (
            module.__file__ is None
            or path.is_symlink()
            or not path.is_file()
            or Path(module.__file__).resolve() != path.resolve()
        ):
            raise ValueError(
                "Loaded native support owner differs from selected checkout"
            )
        result[name] = _hash(path)
    return result


def count_windows(
    bp: np.ndarray, raw: np.ndarray, windows: tuple[tuple[int, int], ...]
) -> list[tuple[int, int]]:
    """Count valid and missing pixel-years without imputing source fill."""
    if (
        bp.ndim != 1
        or not np.issubdtype(bp.dtype, np.integer)
        or raw.ndim != 3
        or raw.shape[0] != len(bp)
        or raw.dtype != np.dtype("int16")
    ):
        raise ValueError("Native time and pixel axes differ")
    if any(
        type(lower) is not int or type(upper) is not int or lower >= upper
        for lower, upper in windows
    ):
        raise ValueError("Native windows require ordered integer boundaries")
    if len(set(map(int, bp))) != len(bp):
        raise ValueError("Native time labels must be unique")
    if np.any((raw != -32768) & ((raw < 0) | (raw > 10000))):
        raise ValueError("Native packed values exceed their admitted domain")
    result = []
    for lower, upper in windows:
        selected = raw[(bp >= lower) & (bp < upper)]
        missing = int(np.count_nonzero(selected == -32768))
        result.append((int(selected.size) - missing, missing))
    return result


def scan(repository: Path, source: Path) -> dict[str, Any]:
    """Read actual chunks once per geographic group and preserve all keys."""
    if source.is_symlink():
        raise ValueError("Native source must not be a symlink")
    root, source = repository.resolve(), source.resolve()
    owners = _owners(root)
    spatial_path = root / _SPATIAL
    spatial_sha = _hash(spatial_path)
    if spatial_sha != _SPATIAL_SHA:
        raise ValueError("Retained spatial source receipt differs")
    spatial = json.loads(spatial_path.read_bytes())
    sample_path = root / _SAMPLE
    sample_sha = _hash(sample_path)
    if sample_sha != spatial["native_sample_sha256"]:
        raise ValueError("Retained native sample identity differs")
    with np.load(sample_path, allow_pickle=False) as sample:
        sample_values = np.asarray(sample["land_use_packed"])
        sample_lat = np.asarray(sample["latitude"])
        sample_lon = np.asarray(sample["longitude"])
        sample_time = np.asarray(sample["time_bp"])
    if sample_values.shape != (3, 216, 336) or sample_time.tolist() != [
        8000,
        4050,
        100,
    ]:
        raise ValueError("Retained native sample axes differ")
    inventory = temporal_inventory.build(root)
    input_hashes = dict(inventory["source_sha256"])
    input_hashes[inputs.SOURCE] = _hash(root / inputs.SOURCE)
    _verify_input_hashes(root, input_hashes)
    if source.stat().st_size != SOURCE_BYTES or _hash(source) != SOURCE_SHA256:
        raise ValueError("KK10 source bytes differ from the admitted source")
    h5py = import_module("h5py")
    centers: dict[str, tuple[float, float]] = {}
    for cell in inputs.load_cells(root):
        coordinate = (cell.longitude, cell.latitude)
        if cell.grid_id in centers and centers[cell.grid_id] != coordinate:
            raise ValueError("Grid center changes between windows")
        centers[cell.grid_id] = coordinate
    if len(centers) != 26 or len(set(centers.values())) != 26:
        raise ValueError("Published grid frame differs")
    spatial_keys = {(row["grid_id"], row["point_label_bp"]) for row in spatial["rows"]}
    if len(spatial["rows"]) != 78 or spatial_keys != {
        (grid, bp) for grid in centers for bp in (8000, 4050, 100)
    }:
        raise ValueError("Retained spatial snapshot keys differ")
    if len(inventory["rows"]) != 650 or any(
        row["grid_id"] not in centers
        or centers[row["grid_id"]] != (float(row["longitude"]), float(row["latitude"]))
        for row in inventory["rows"]
    ):
        raise ValueError("Temporal and native grid source ownership differ")
    accum = {grid: [[0, 0] for _ in temporal_inventory.WINDOWS] for grid in centers}
    snapshots: dict[tuple[str, int], int] = {}
    chunk_groups: dict[
        tuple[int, int], list[tuple[str, tuple[int, ...], tuple[int, ...]]]
    ] = defaultdict(list)
    with h5py.File(source, "r") as handle:
        lat, lon, bp, year = (
            np.asarray(handle[key][:]) for key in ("lat", "lon", "time", "year")
        )
        native.validate_axes(lat, lon, bp, year)
        lat_start = int(np.searchsorted(lat, sample_lat[0]))
        lon_start = int(np.searchsorted(lon, sample_lon[0]))
        np.testing.assert_array_equal(
            lat[lat_start : lat_start + len(sample_lat)], sample_lat
        )
        np.testing.assert_array_equal(
            lon[lon_start : lon_start + len(sample_lon)], sample_lon
        )
        raw = handle["land_use"]
        if (
            raw.shape != (7901, 2160, 4320)
            or raw.chunks != (100, 120, 120)
            or raw.dtype != np.dtype("int16")
            or raw.attrs["_FillValue"] != -32768
            or raw.attrs["units"] != b"fraction"
        ):
            raise ValueError("Native land-use array or packing differs")
        if raw.attrs["scale_factor"] != np.float32(0.0001) or raw.attrs[
            "add_offset"
        ] != np.float32(0):
            raise ValueError("Native land-use scale differs")
        for grid, (x, y) in centers.items():
            xs = spatial_support.aligned_axis(lon.tolist(), x - 0.5)
            ys = spatial_support.aligned_axis(lat.tolist(), y - 0.5)
            gx, gy = xs[0] // 120, ys[0] // 120
            if any(index // 120 != gx for index in xs) or any(
                index // 120 != gy for index in ys
            ):
                raise ValueError("Native target crosses a spatial chunk boundary")
            chunk_groups[gy, gx].append((grid, ys, xs))
        for (gy, gx), targets in chunk_groups.items():
            for start in range(0, len(bp), 100):
                stop = min(start + 100, len(bp))
                block = np.asarray(
                    raw[
                        start:stop, gy * 120 : (gy + 1) * 120, gx * 120 : (gx + 1) * 120
                    ]
                )
                for grid, ys, xs in targets:
                    pixel = block[
                        :,
                        ys[0] - gy * 120 : ys[-1] - gy * 120 + 1,
                        xs[0] - gx * 120 : xs[-1] - gx * 120 + 1,
                    ]
                    counts = count_windows(
                        bp[start:stop], pixel, temporal_inventory.WINDOWS
                    )
                    for index, (valid, missing) in enumerate(counts):
                        accum[grid][index][0] += valid
                        accum[grid][index][1] += missing
                    for point in (8000, 4050, 100):
                        positions = np.flatnonzero(bp[start:stop] == point)
                        if len(positions):
                            retained = sample_values[
                                (8000, 4050, 100).index(point),
                                ys[0] - lat_start : ys[-1] - lat_start + 1,
                                xs[0] - lon_start : xs[-1] - lon_start + 1,
                            ]
                            if not np.array_equal(pixel[int(positions[0])], retained):
                                raise ValueError(
                                    "Native pixel values differ from retained sample"
                                )
                            snapshots[grid, point] = int(
                                np.count_nonzero(pixel[int(positions[0])] != -32768)
                            )
    for row in spatial["rows"]:
        if (
            snapshots.get((row["grid_id"], row["point_label_bp"]))
            != row["valid_pixel_count"]
        ):
            raise ValueError("Native source differs from retained spatial snapshot")
    rows = []
    for grid in sorted(centers, key=int):
        for (lower, upper), (valid, missing) in zip(
            temporal_inventory.WINDOWS, accum[grid], strict=True
        ):
            labels = max(0, min(upper, 8001) - max(lower, 100))
            if valid + missing != labels * 144:
                raise ValueError("Native pixel-years are incomplete")
            rows.append(
                {
                    "grid_id": grid,
                    "younger_bp": lower,
                    "older_bp": upper,
                    "source_point_labels": labels,
                    "valid_pixel_years": valid,
                    "missing_pixel_years": missing,
                }
            )
    if len(rows) != 650 or len(snapshots) != 78:
        raise ValueError("Native support frame differs")
    if (
        _owners(root) != owners
        or _hash(spatial_path) != spatial_sha
        or _hash(sample_path) != sample_sha
        or _hash(source) != SOURCE_SHA256
    ):
        raise ValueError("Native source or owner changed during scanning")
    _verify_input_hashes(root, input_hashes)
    return {
        "schema": "swedish-native-window-support.v1",
        "native_source_sha256": SOURCE_SHA256,
        "spatial_receipt_sha256": spatial_sha,
        "native_sample_sha256": sample_sha,
        "reader_versions": {"h5py": h5py.__version__, "numpy": np.__version__},
        "owner_sha256": owners,
        "input_sha256": input_hashes,
        "chunk_shape": [100, 120, 120],
        "spatial_chunk_count": len(chunk_groups),
        "point_label_policy": "Half-open BP label selection, not observed interval duration.",
        "limitations": [
            "Native datum, inferred pixel edges and physical land mask remain unqualified.",
            "Counts describe finite model pixels, not observed pollen or Swedish land.",
            "Pre/post byte hashes are not an atomic source snapshot.",
        ],
        "rows": rows,
    }


def main() -> None:
    """Print a source-bound native window-support receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(scan(args.repository, args.source), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
