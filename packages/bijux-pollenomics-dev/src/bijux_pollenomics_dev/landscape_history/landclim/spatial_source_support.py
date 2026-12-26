"""Balance retained native KK10 pixels against published LandClim grid cells."""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
from importlib import import_module
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np

from . import (
    country_allocation,
    country_allocation_evidence,
    inputs,
    paired_sensitivity,
    spatial_support,
)

_SELF = "bijux_pollenomics_dev.landscape_history.landclim.spatial_source_support"
_NATIVE = Path(
    "reports/science/swedish-landscape-history/kk10-native/native-receipt.json"
)
_SAMPLE = _NATIVE.parent / "nordic-sample.npz"
_NATIVE_SHA = "19d9e885233422b7908f8ccbeab73775f5ccdb69badad9fd8491098c24185b68"
pyproj = import_module("pyproj")
shapely = import_module("shapely")
geometry = import_module("shapely.geometry")
ops = import_module("shapely.ops")


def _hash(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Required spatial source is unavailable")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _owners(root: Path) -> dict[str, str]:
    result = country_allocation_evidence._owners(root)
    for name, module in (
        (_SELF, sys.modules[__name__]),
        (spatial_support.__name__, spatial_support),
    ):
        expected = (
            root
            / "packages/bijux-pollenomics-dev/src"
            / (name.replace(".", "/") + ".py")
        )
        if (
            module.__file__ is None
            or expected.is_symlink()
            or Path(module.__file__).resolve() != expected.resolve()
        ):
            raise ValueError("Loaded spatial owner differs from selected checkout")
        result[name] = _hash(expected)
    return result


def _polygon_area(value: Any, geod: Any) -> float:
    if value.is_empty:
        return 0.0
    if value.geom_type == "Polygon":
        dense = ops.orient(shapely.segmentize(value, 0.005), sign=1.0)
        return abs(float(geod.geometry_area_perimeter(dense)[0]))
    if value.geom_type in ("MultiPolygon", "GeometryCollection"):
        return math.fsum(_polygon_area(part, geod) for part in value.geoms)
    if value.geom_type in ("Point", "MultiPoint", "LineString", "MultiLineString"):
        return 0.0
    raise ValueError("Unexpected polygon intersection")


def _fraction_range(
    values: list[Fraction | None], whole: list[float], inside: list[float]
) -> list[float] | None:
    denominator = sum((Fraction.from_float(area) for area in inside), Fraction())
    if not denominator:
        return None
    low = high = Fraction()
    for value, area, part in zip(values, whole, inside, strict=True):
        a, b = Fraction.from_float(area), Fraction.from_float(part)
        if not 0 <= b <= a or a <= 0:
            raise ValueError("Intersection area exceeds native pixel")
        if value is None:
            high += b
        else:
            lower, upper = country_allocation.bounds(value, b / a)
            low += a * lower
            high += a * upper
    return [
        max(0.0, math.nextafter(float(low / denominator), -math.inf)),
        min(1.0, math.nextafter(float(high / denominator), math.inf)),
    ]


def build(repository: Path) -> dict[str, Any]:
    """Reconcile bounded actual pixel support without inventing missing masks."""
    root = repository.resolve()
    owners = _owners(root)
    native_path, sample_path = root / _NATIVE, root / _SAMPLE
    if _hash(native_path) != _NATIVE_SHA:
        raise ValueError("Native KK10 receipt changed")
    receipt = json.loads(native_path.read_bytes())
    sample_sha = receipt["sample_sha256"]
    if _hash(sample_path) != sample_sha:
        raise ValueError("Native KK10 sample changed")
    diagnostic = paired_sensitivity.diagnostic(
        root, country_weights=True, cereal_components=True
    )
    source_pins = {
        **diagnostic["input_sha256"],
        **diagnostic["published_source_sha256"],
        **diagnostic["country_weighted"]["boundary_sha256"],
    }
    boundary_path = root / paired_sensitivity.COUNTRY_BOUNDARY
    boundary = json.loads(boundary_path.read_bytes())
    sweden = [
        item
        for item in boundary["features"]
        if item["properties"].get("country") == "Sweden"
    ]
    if len(sweden) != 1:
        raise ValueError("Swedish polygon identity differs")
    country = geometry.shape(sweden[0]["geometry"])
    if country.is_empty or not country.is_valid:
        raise ValueError("Invalid Swedish administrative polygon")
    shapely.prepare(country)
    geod = pyproj.Geod(a=6371008.8, b=6371008.8)
    centers: dict[str, tuple[float, float]] = {}
    for item in inputs.load_cells(root):
        center = (item.longitude, item.latitude)
        if item.grid_id in centers and centers[item.grid_id] != center:
            raise ValueError("Grid center changes across windows")
        centers[item.grid_id] = center
    if len(centers) != 26 or len(set(centers.values())) != 26:
        raise ValueError("Published grid frame differs")
    rows: list[dict[str, Any]] = []
    with np.load(sample_path, allow_pickle=False) as native:
        latitudes = native["latitude"].tolist()
        longitudes = native["longitude"].tolist()
        data = native["land_use_packed"]
        times = native["time_bp"].tolist()
        if data.shape != (3, 216, 336) or times != [8000, 4050, 100]:
            raise ValueError("Retained native sample axes differ")
        fill = int(native["fill_value"])
        scale = Fraction.from_float(float(native["scale_factor"]))
        offset = Fraction.from_float(float(native["add_offset"]))
        if fill != -32768 or scale <= 0 or offset != 0:
            raise ValueError("Retained native sample packing differs")
        for grid, (lon, lat) in sorted(centers.items(), key=lambda pair: int(pair[0])):
            xs = spatial_support.aligned_axis(longitudes, lon - 0.5)
            ys = spatial_support.aligned_axis(latitudes, lat - 0.5)
            axis_snap_max = max(
                *(
                    abs(longitudes[index] - (lon - 0.5 + (offset + 0.5) / 12))
                    for offset, index in enumerate(xs)
                ),
                *(
                    abs(latitudes[index] - (lat - 0.5 + (offset + 0.5) / 12))
                    for offset, index in enumerate(ys)
                ),
            )
            whole_areas, admin_areas, positions = [], [], []
            relations = {"inside": 0, "outside": 0, "boundary": 0}
            boundary_examples: list[dict[str, Any]] = []
            for j, yi in enumerate(ys):
                for i, xi in enumerate(xs):
                    west, south = lon - 0.5 + i / 12, lat - 0.5 + j / 12
                    pixel = geometry.box(west, south, west + 1 / 12, south + 1 / 12)
                    whole = _polygon_area(pixel, geod)
                    if country.contains(pixel):
                        relation, admin = "inside", whole
                    elif not country.intersects(pixel):
                        relation, admin = "outside", 0.0
                    else:
                        relation, admin = (
                            "boundary",
                            _polygon_area(country.intersection(pixel), geod),
                        )
                    if not 0 <= admin <= whole or whole <= 0:
                        raise ValueError("Invalid native pixel intersection")
                    relations[relation] += 1
                    if relation == "boundary" and len(boundary_examples) < 2:
                        boundary_examples.append(
                            {
                                "sample_latitude_index": yi,
                                "sample_longitude_index": xi,
                                "native_center_latitude": latitudes[yi],
                                "native_center_longitude": longitudes[xi],
                            }
                        )
                    whole_areas.append(whole)
                    admin_areas.append(admin)
                    positions.append((yi, xi))
            expected = diagnostic["country_weighted"]["cell_areas"][grid]
            whole_total, admin_total = math.fsum(whole_areas), math.fsum(admin_areas)
            whole_residual = whole_total - expected["whole_m2"]
            admin_residual = admin_total - expected["represented_m2"]
            if (
                abs(whole_residual) > expected["whole_m2"] * 1e-6
                or abs(admin_residual) > expected["whole_m2"] * 1e-6
            ):
                raise ValueError(
                    "Native subcell geometry does not balance against country owner"
                )
            for k, bp in enumerate(times):
                values = []
                for yi, xi in positions:
                    raw = int(data[k, yi, xi])
                    value = None if raw == fill else raw * scale + offset
                    if value is not None and not 0 <= value <= 1:
                        raise ValueError("Native land-use fraction is outside support")
                    values.append(value)
                floats = [
                    float(value) if value is not None else None for value in values
                ]
                observed, missing, weighted = spatial_support.weighted_fraction(
                    floats, whole_areas
                )
                equal = (
                    None
                    if missing
                    else math.fsum(value for value in floats if value is not None)
                    / len(floats)
                )
                admin_observed = math.fsum(
                    area
                    for area, value in zip(admin_areas, values, strict=True)
                    if value is not None
                )
                admin_missing = math.fsum(
                    area
                    for area, value in zip(admin_areas, values, strict=True)
                    if value is None
                )
                rows.append(
                    {
                        "grid_id": grid,
                        "longitude": lon,
                        "latitude": lat,
                        "point_label_bp": bp,
                        "pixel_count": len(positions),
                        "maximum_axis_snap_degrees": axis_snap_max,
                        "pixel_overlap_m2_under_inferred_edges": 0,
                        "valid_pixel_count": sum(value is not None for value in values),
                        "missing_pixel_count": sum(value is None for value in values),
                        "pixel_relation_to_administrative_polygon": relations,
                        "boundary_pixel_examples": boundary_examples,
                        "whole_area_m2": whole_total,
                        "observed_area_m2": observed,
                        "missing_area_m2": missing,
                        "observed_land_use_mass_m2": math.fsum(
                            area * value
                            for area, value in zip(whole_areas, floats, strict=True)
                            if value is not None
                        ),
                        "administrative_area_m2": admin_total,
                        "administrative_observed_area_m2": admin_observed,
                        "administrative_missing_area_m2": admin_missing,
                        "outside_administrative_area_m2": whole_total - admin_total,
                        "whole_geometry_residual_m2": whole_residual,
                        "administrative_geometry_residual_m2": admin_residual,
                        "equal_pixel_fraction": equal,
                        "area_weighted_fraction": weighted,
                        "conditional_administrative_fraction_bounds": _fraction_range(
                            values, whole_areas, admin_areas
                        ),
                        "terrestrial_intersection": "unavailable: no qualified water or historical land mask",
                        "coastal_status": "unavailable: administrative boundary is not a qualified coastline",
                        "outside_country_land": "unavailable: outside administrative area is not classified as foreign land or water",
                        "hyde_support": "unavailable: native release, country codes and rights remain unresolved",
                    }
                )
    rankings = {}
    for bp in (8000, 4050, 100):
        complete = [
            row
            for row in rows
            if row["point_label_bp"] == bp and row["area_weighted_fraction"] is not None
        ]
        equal_ranked = sorted(
            complete, key=lambda row: (row["equal_pixel_fraction"], row["grid_id"])
        )
        area = sorted(
            complete, key=lambda row: (row["area_weighted_fraction"], row["grid_id"])
        )
        a_rank = {row["grid_id"]: rank for rank, row in enumerate(area, 1)}
        rankings[str(bp)] = {
            "complete_grid_count": len(complete),
            "largest_rank_displacement": max(
                (
                    abs(rank - a_rank[row["grid_id"]])
                    for rank, row in enumerate(equal_ranked, 1)
                ),
                default=0,
            ),
            "tie_rule": "ascending grid identifier",
        }
    if (
        _owners(root) != owners
        or _hash(native_path) != _NATIVE_SHA
        or _hash(sample_path) != sample_sha
    ):
        raise ValueError("A spatial source or owner changed during analysis")
    if any(_hash(root / name) != expected for name, expected in source_pins.items()):
        raise ValueError("A spatial input changed during analysis")
    return {
        "schema": "swedish-land-use-spatial-support.v1",
        "owner_sha256": owners,
        "native_receipt_sha256": _NATIVE_SHA,
        "native_sample_sha256": sample_sha,
        "source_sha256": source_pins,
        "country_boundary_sha256": diagnostic["country_weighted"]["boundary_sha256"],
        "geometry_runtime": {
            "numpy": np.__version__,
            "shapely": shapely.__version__,
            "geos": shapely.geos_version_string,
            "pyproj": pyproj.__version__,
            "proj": pyproj.proj_version_str,
        },
        "scope": "Three native point-label slabs and 26 published modeled grids; all overlay areas condition on coordinate compatibility and an administrative polygon including water.",
        "limits": [
            "The polygon is CRS84; the retained native latitude/longitude datum has not been separately qualified. Coordinate compatibility is an explicit unverified assumption.",
            "Five-arcminute pixel edges are inferred from native centers; each center is snapped to the aligned lattice within 1e-9 degrees for this conditional overlay.",
            "Native fill is missing, not classified as water.",
            "Foreign land and water outside the administrative polygon are not separated.",
            "No native land mask, historical shoreline or HYDE release/country-code geometry is admitted.",
            "Point labels do not establish matched temporal support or validate the pollen reconstruction.",
            "Bounds condition on computed geometry, source values and unconstrained subpixel allocations; no geometry or source uncertainty bound is established.",
        ],
        "ranking": rankings,
        "rows": rows,
    }


def main() -> None:
    """Write the bounded spatial account to standard output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.repository), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
