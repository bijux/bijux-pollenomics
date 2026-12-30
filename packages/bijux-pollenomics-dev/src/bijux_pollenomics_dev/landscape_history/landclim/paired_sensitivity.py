"""Matched-cell sensitivity of retained Swedish modeled cover.

Run with ``python -m bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity``.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Callable
import csv
import hashlib
import json
from math import fsum, isclose
from pathlib import Path
import sys
from typing import Any

from .aggregation import BAND_COUNTS, band_index, cell_area_km2
from .classification import CLOSURE_TOLERANCE_PP, METRIC_KEYS, classify_means
from .indicators.analysis import derive_rows
from .indicators.inputs import BASE_CSV, BASE_SHA256, BaseRow, read_base_rows
from .inputs import (
    BOUNDARY_AUTHORITY_PATHS,
    SOURCE,
    CellWindow,
    _finite_coordinate,
    load_cells,
)
from .paired_arithmetic import verify_matched_arithmetic
from .source_correspondence import (
    PREDECESSOR_RECEIPT,
    SOURCE_MODULES,
    reconcile_published_cells,
)

DISPOSITIONS = "reports/science/swedish-landscape-history/cell-dispositions.csv"
SOURCE_READER = "reports/science/swedish-landscape-history/README.md"
INDEPENDENT_CHECK = "reports/science/swedish-landscape-history/independent-check.json"
PINS = {
    SOURCE: "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e",
    BASE_CSV: BASE_SHA256,
    DISPOSITIONS: "6c454e2f6729380f07d235bb6d03637e2388d2661f0f946c3b1b17db54acf92d",
    SOURCE_READER: "08175b173c2a3a671163739ad0988e72dca9647a29951e1c2cca54bf75780c3e",
    INDEPENDENT_CHECK: "98fb8d33c65093242f40b4dca3befeb50b07164a30f69a8c9dd9b3bc175d3782",
}
PUBLISHED_SOURCE_PATHS = (
    "data/landclim/raw/landclim_sources.json",
    "data/landclim/raw/landclim_i_land_cover_types.xlsx",
    "data/landclim/raw/landclim_i_plant_functional_types.xlsx",
    "data/landclim/raw/landclim_ii_contributors.xlsx",
    "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx",
    "data/landclim/raw/landclim_ii_reveals_results.zip",
    "data/landclim/raw/landclim_ii_site_metadata.xlsx",
    "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv",
    "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx",
    PREDECESSOR_RECEIPT,
    *BOUNDARY_AUTHORITY_PATHS,
)
COUNTRY_BOUNDARY = "data/boundaries/normalized/nordic_country_boundaries.geojson"
COUNTRY_DECISIONS = "data/boundaries/review/country-decisions/landclim.json"
COUNTRY_PINS = {
    COUNTRY_BOUNDARY: "8c011078f381380e0384edcf2b056ac5fbf5ae33d8f497e0e48b6347663c9394",
    COUNTRY_DECISIONS: "db636ca1ae45ec31e190bf5c8c9f2345c27f675740cf2bbcba16dd254ba975c8",
}
OLDER = (100, 350)
YOUNGER = (0, 100)
CALCULATION_MODULES = (
    "bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity",
    "bijux_pollenomics_dev.landscape_history.landclim.paired_arithmetic",
    "bijux_pollenomics_dev.landscape_history.landclim.aggregation",
    "bijux_pollenomics_dev.landscape_history.landclim.classification",
    "bijux_pollenomics_dev.landscape_history.landclim.partition_check",
    "bijux_pollenomics_dev.landscape_history.landclim.inputs",
    "bijux_pollenomics_dev.landscape_history.landclim.source_cohort",
    "bijux_pollenomics_dev.landscape_history.landclim.source_correspondence",
    *(module.__name__ for module in SOURCE_MODULES),
    "bijux_pollenomics_dev.landscape_history.landclim.indicators.analysis",
    "bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs",
    "bijux_pollenomics.reporting.modeled_context.contracts",
    "bijux_pollenomics.reporting.modeled_context.metric_families",
)


def _reconcile(
    cells: tuple[CellWindow, ...], dispositions: list[dict[str, str]]
) -> None:
    expected = {(c.grid_id, c.younger_bp, c.older_bp): c for c in cells}
    if len(expected) != len(cells) or len(dispositions) != len(expected):
        raise ValueError("Duplicate or missing cell/window")
    seen = set()
    for row in dispositions:
        key = (row["grid_id"], int(row["younger_bp"]), int(row["older_bp"]))
        if key in seen or key not in expected:
            raise ValueError("Duplicate or unexpected disposition key")
        seen.add(key)
        c = expected[key]
        if (row["quality"], row["status"], row["reason"]) != (
            c.quality,
            c.status,
            c.reason,
        ):
            raise ValueError("Disposition mask changed")
        if (
            not _finite_coordinate(c.longitude)
            or not _finite_coordinate(c.latitude)
            or float(row["longitude"]) != c.longitude
            or float(row["latitude"]) != c.latitude
        ):
            raise ValueError("Disposition coordinates changed")
        values = (
            classify_means(c.estimates)
            if c.status == "eligible"
            else dict.fromkeys(METRIC_KEYS)
        )
        for metric, value in values.items():
            raw = row[metric]
            if value is None:
                if raw != "":
                    raise ValueError("Unavailable disposition has a value")
            elif not raw or not isclose(
                float(raw), value, rel_tol=0, abs_tol=CLOSURE_TOLERANCE_PP
            ):
                raise ValueError("Disposition modeled value changed")
    if seen != set(expected):
        raise ValueError("Missing disposition key")


def analyze(
    cells: tuple[CellWindow, ...],
    base_rows: list[BaseRow],
    dispositions: list[dict[str, str]],
    *,
    cereal_components: bool = False,
    verify_exact: bool = False,
    _area_weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Compare support after reconciling caller-supplied data.

    Aggregate checks do not authenticate individual cereal components: an
    offsetting swap can preserve total cereals. Use ``diagnostic`` to check
    the retained source identities before and after loading.
    """
    _reconcile(cells, dispositions)
    if _area_weights is not None:
        from math import isfinite

        if set(_area_weights) != {c.grid_id for c in cells} or any(
            not isfinite(weight) or weight <= 0 for weight in _area_weights.values()
        ):
            raise ValueError("Invalid represented-area weights")
    rows = derive_rows(cells, base_rows)
    lookup = {
        (
            r["band_count"],
            r["band_index"],
            (r["younger_bp"], r["older_bp"]),
            r["policy"],
        ): r
        for r in rows
        if r["weighting"] == "area"
    }
    if len(lookup) != sum(r["weighting"] == "area" for r in rows):
        raise ValueError("Duplicate baseline cohort")
    by_key = {(c.grid_id, (c.younger_bp, c.older_bp)): c for c in cells}
    results = []
    for n in BAND_COUNTS:
        for i in range(n):
            older = lookup[n, i, OLDER, "available"]
            younger = lookup[n, i, YOUNGER, "available"]
            fixed_old = lookup[n, i, OLDER, "fixed_recent"]
            fixed_new = lookup[n, i, YOUNGER, "fixed_recent"]
            if (
                fixed_old["grid_ids"] != fixed_new["grid_ids"]
                or fixed_old["status"] != fixed_new["status"]
            ):
                raise ValueError("Fixed cohort differs between recent windows")
            ids = sorted(set(older["grid_ids"]) & set(younger["grid_ids"]))
            pairs = [(by_key[g, OLDER], by_key[g, YOUNGER]) for g in ids]
            if any(
                a.longitude != b.longitude
                or a.latitude != b.latitude
                or band_index(a.latitude, n) != i
                for a, b in pairs
            ):
                raise ValueError("Matched cell location changed")
            quality = Counter(
                "high" if a.quality == b.quality == "high" else "low" for a, b in pairs
            )
            metrics = {}
            selected_metrics: tuple[str, ...] = ("source_OL", "cereals")
            if cereal_components:
                selected_metrics += ("rye", "other_cereals")
            for metric in selected_metrics:

                def value(c: CellWindow, name: str = metric) -> float:
                    classified = classify_means(c.estimates)
                    result = (
                        c.estimates[
                            {"rye": "Secale", "other_cereals": "Cerealia.t"}[name]
                        ]
                        if name in ("rye", "other_cereals")
                        else classified[name]
                    )
                    if result is None:
                        raise ValueError("Selected modeled value unavailable")
                    return result

                def area(c: CellWindow) -> float:
                    return (
                        cell_area_km2(c.latitude)
                        if _area_weights is None
                        else _area_weights[c.grid_id]
                    )

                weights = [area(a) for a, _ in pairs]
                older_values = [value(a) for a, _ in pairs]
                younger_values = [value(b) for _, b in pairs]
                changes = [
                    b - a for a, b in zip(older_values, younger_values, strict=True)
                ]

                def mean(ws: list[float], vs: list[float]) -> float | None:
                    return (
                        fsum(w * v for w, v in zip(ws, vs, strict=True)) / fsum(ws)
                        if ws
                        else None
                    )

                loo = (
                    [
                        mean(
                            weights[:j] + weights[j + 1 :],
                            changes[:j] + changes[j + 1 :],
                        )
                        for j in range(len(ids))
                    ]
                    if len(ids) > 1
                    else []
                )
                if any(value is None for value in loo):
                    raise ValueError("Leave-one-out support unexpectedly empty")
                finite_loo = [value for value in loo if value is not None]

                def cohort_mean(
                    grids: list[str],
                    window: tuple[int, int],
                    metric_value: Callable[[CellWindow], float] = value,
                ) -> float | None:
                    selected = [by_key[g, window] for g in grids]
                    return mean(
                        [area(c) for c in selected], [metric_value(c) for c in selected]
                    )

                before, after = (
                    (
                        older["metrics"][metric]["mean"],
                        younger["metrics"][metric]["mean"],
                    )
                    if _area_weights is None
                    else (
                        cohort_mean(older["grid_ids"], OLDER),
                        cohort_mean(younger["grid_ids"], YOUNGER),
                    )
                )
                fixed_before, fixed_after = (
                    (
                        fixed_old["metrics"][metric]["mean"],
                        fixed_new["metrics"][metric]["mean"],
                    )
                    if _area_weights is None
                    else (
                        cohort_mean(fixed_old["grid_ids"], OLDER),
                        cohort_mean(fixed_new["grid_ids"], YOUNGER),
                    )
                )
                metrics[metric] = {
                    "matched_older_mean": mean(weights, older_values),
                    "matched_younger_mean": mean(weights, younger_values),
                    "available_older_mean": before,
                    "available_younger_mean": after,
                    "fixed_recent_older_mean": fixed_before,
                    "fixed_recent_younger_mean": fixed_after,
                    "matched_change_pp": mean(weights, changes),
                    "available_change_pp": after - before
                    if after is not None and before is not None
                    else None,
                    "cell_changes_pp": dict(zip(ids, changes, strict=True)),
                    "sign_counts": {
                        "negative": sum(x < 0 for x in changes),
                        "zero": sum(x == 0 for x in changes),
                        "positive": sum(x > 0 for x in changes),
                    },
                    "leave_one_out_change_pp": dict(zip(ids, finite_loo, strict=True))
                    if finite_loo
                    else {},
                    "leave_one_out_range_pp": [min(finite_loo), max(finite_loo)]
                    if finite_loo
                    else None,
                }
                if verify_exact:
                    metrics[metric]["represented_arithmetic_bounds_pp"] = (
                        verify_matched_arithmetic(
                            list(zip(ids, weights, older_values, strict=True)),
                            list(
                                zip(
                                    ids,
                                    (area(b) for _, b in pairs),
                                    younger_values,
                                    strict=True,
                                )
                            ),
                            metrics[metric]["matched_change_pp"],
                            metrics[metric]["leave_one_out_change_pp"],
                            reported_means=(
                                metrics[metric]["matched_older_mean"],
                                metrics[metric]["matched_younger_mean"],
                            ),
                        )
                    )
            results.append(
                {
                    "band_count": n,
                    "band_index": i,
                    "south_latitude": older["south_latitude"],
                    "north_latitude": older["north_latitude"],
                    "older_available_grid_ids": older["grid_ids"],
                    "younger_available_grid_ids": younger["grid_ids"],
                    "matched_grid_ids": ids,
                    "matched_quality": {"high": quality["high"], "low": quality["low"]},
                    "fixed_recent_grid_ids": fixed_old["grid_ids"],
                    "fixed_recent_status": fixed_old["status"],
                    "metrics": metrics,
                }
            )
    return results


def _pins(repository: Path) -> dict[str, str]:
    return {
        name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
        for name in PINS
    }


def _calculation_pins() -> dict[str, str]:
    pins = {}
    for name in CALCULATION_MODULES:
        module = (
            sys.modules["__main__"]
            if name.endswith(".paired_sensitivity") and __name__ == "__main__"
            else sys.modules[name]
        )
        if module.__file__ is None:
            raise ValueError("Calculation source path unavailable")
        pins[name] = hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
    return pins


def diagnostic(
    repository: Path,
    *,
    cereal_components: bool = False,
    country_weights: bool = False,
    verify_exact: bool = False,
) -> dict[str, Any]:
    """Return a source-pinned diagnostic without publishing a file."""
    repository = repository.resolve()
    if _pins(repository) != PINS:
        raise ValueError("Retained input identity changed")
    calculation_pins = _calculation_pins()
    source_paths = PUBLISHED_SOURCE_PATHS
    source_pins = {
        name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
        for name in source_paths
    }
    country_before = (
        {
            name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
            for name in COUNTRY_PINS
        }
        if country_weights
        else {}
    )
    if country_weights and country_before != COUNTRY_PINS:
        raise ValueError("Retained country boundary identity changed")
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    centers: dict[str, tuple[float, float]] = {}
    if country_weights:
        seen_windows: set[tuple[str, int, int]] = set()
        for cell in cells:
            key = (cell.grid_id, cell.younger_bp, cell.older_bp)
            if key in seen_windows:
                raise ValueError("Duplicate source cell/window")
            seen_windows.add(key)
            center = (cell.longitude, cell.latitude)
            if cell.grid_id in centers and centers[cell.grid_id] != center:
                raise ValueError("Source grid center changes between windows")
            centers[cell.grid_id] = center
    rows = read_base_rows(repository / BASE_CSV)
    with (repository / DISPOSITIONS).open(newline="", encoding="utf-8") as stream:
        dispositions = list(csv.DictReader(stream))
    results = analyze(
        cells,
        rows,
        dispositions,
        cereal_components=cereal_components,
        verify_exact=verify_exact,
    )
    country_result: dict[str, Any] = {}
    if country_weights:
        from . import country_weights as country_geometry

        boundary_path = repository / COUNTRY_BOUNDARY
        decision_path = repository / COUNTRY_DECISIONS
        decision = json.loads(decision_path.read_bytes())
        authority = decision.get("boundary_authority", {})
        if (
            decision.get("coordinate_reference_system") != "EPSG:4326"
            or decision.get("coordinate_axis_order") != "longitude,latitude"
            or authority.get("normalized_artifact_sha256")
            != COUNTRY_PINS[COUNTRY_BOUNDARY]
        ):
            raise ValueError("Country boundary CRS or source identity changed")
        helper_path = Path(country_geometry.__file__)
        helper_sha = hashlib.sha256(helper_path.read_bytes()).hexdigest()
        areas = country_geometry.represented_cell_areas(
            json.loads(boundary_path.read_bytes()), centers
        )
        country_bands = analyze(
            cells,
            rows,
            dispositions,
            cereal_components=cereal_components,
            verify_exact=verify_exact,
            _area_weights={
                grid: item["represented_m2"] for grid, item in areas.items()
            },
        )
        from importlib import import_module

        pyproj = import_module("pyproj")
        shapely = import_module("shapely")

        country_result = {
            "scope": "Swedish administrative-polygon represented area for the same center-selected modeled cells; not land-only, a national census, measured vegetation, or historical replay.",
            "boundary_sha256": COUNTRY_PINS,
            "geometry_source_sha256": helper_sha,
            "geometry_runtime": {
                "shapely": shapely.__version__,
                "geos": shapely.geos_version_string,
                "pyproj": pyproj.__version__,
                "proj": pyproj.proj_version_str,
            },
            "area_method": "EPSG:4326 longitude/latitude intersection; straight coordinate edges densified to 0.005 degrees; spherical geodesic area with radius 6371008.8 metres; all polygonal parts retained, no sliver removal.",
            "input_identity_scope": "Boundary and calculation hashes are checked before and after; they do not authenticate loaded runtime or bind each read to one open file.",
            "cell_areas": areas,
            "bands": country_bands,
        }
        if {
            name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
            for name in COUNTRY_PINS
        } != country_before or hashlib.sha256(
            helper_path.read_bytes()
        ).hexdigest() != helper_sha:
            raise ValueError(
                "Country boundary or calculation identity changed during analysis"
            )
    source_after = {
        name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
        for name in source_paths
    }
    if (
        _pins(repository) != PINS
        or _calculation_pins() != calculation_pins
        or source_after != source_pins
    ):
        raise ValueError("Input or calculation identity changed during analysis")
    return {
        "schema_version": (
            "swedish-landclim-paired-sensitivity.v3"
            if country_weights
            else "swedish-landclim-paired-sensitivity.v2"
            if cereal_components
            else "swedish-landclim-paired-sensitivity.v1"
        ),
        **(
            {
                "component_identity_scope": (
                    "Each source cell/window is reconciled against the published "
                    "native-variable means and standard errors. Source hash gates "
                    "do not bind every read to a single opened file or establish "
                    "independent validation."
                )
            }
            if cereal_components
            else {}
        ),
        "scope": "Modeled whole-cell percentage cover; not independent observations, acquisition authentication, or new reconstruction. Spatial ranges and leave-one-out values are not confidence intervals.",
        "source_attribution": "Fyfe et al. (2021), PANGAEA 937075, https://doi.org/10.1594/PANGAEA.937075, CC BY 4.0, as recorded in the pinned retained source reader. Derived modeled cover; original ZIP/XLSX and historical execution were not replayed.",
        "independent_check_scope": "Pinned retained check is historical; this calculation is not an independent rerun of it.",
        "input_identity_scope": "Input and calculation hashes are checked before and after the run; they do not bind every read to a single opened file or authenticate concurrent changes.",
        "older_bp": OLDER,
        "younger_bp": YOUNGER,
        "weighting": "spherical whole-cell area proportional to cosine of center latitude",
        "input_sha256": PINS,
        "published_source_sha256": source_pins,
        "calculation_sha256": calculation_pins,
        "bands": results,
        **({"country_weighted": country_result} if country_weights else {}),
    }


def main() -> None:
    """Print the source-pinned diagnostic as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument(
        "--cereal-components",
        action="store_true",
        help="Include modeled Secale and pooled non-rye cereal components.",
    )
    parser.add_argument(
        "--country-weights",
        action="store_true",
        help="Compare unchanged cohorts using represented Swedish polygon area.",
    )
    parser.add_argument(
        "--verify-exact",
        action="store_true",
        help="Check and enclose matched contrasts and grid exclusions on the represented values.",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            diagnostic(
                args.repository,
                cereal_components=args.cereal_components,
                country_weights=args.country_weights,
                verify_exact=args.verify_exact,
            ),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
