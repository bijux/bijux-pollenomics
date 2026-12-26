"""Reconcile conditional country allocation bounds with published source cells."""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
from typing import Any

from . import (
    country_allocation,
    country_weights,
    inputs,
    paired_sensitivity,
    paired_source_evidence,
)

_SELF = "bijux_pollenomics_dev.landscape_history.landclim.country_allocation_evidence"
_OWNER_NAMES = (
    *paired_sensitivity.CALCULATION_MODULES,
    country_allocation.__name__,
    country_weights.__name__,
    paired_source_evidence.__name__,
    _SELF,
)
_WINDOWS = ("100-350 BP", "0-100 BP")
_GROUPS = {"OL": (0, 1, 2), "AL": (0, 1), "Secale": (0,)}


def _owners(root: Path) -> dict[str, str]:
    """Bind every loaded source calculation to this selected checkout."""
    result = {}
    for name in _OWNER_NAMES:
        module = (
            sys.modules[__name__] if name == _SELF else importlib.import_module(name)
        )
        prefix = (
            "bijux-pollenomics-dev"
            if name.startswith("bijux_pollenomics_dev")
            else "bijux-pollenomics"
        )
        relative = name.replace(".", "/") + ".py"
        path = root / "packages" / prefix / "src" / relative
        if not path.exists():
            path = (
                root
                / "packages"
                / prefix
                / "src"
                / name.replace(".", "/")
                / "__init__.py"
            )
        if (
            module.__file__ is None
            or path.is_symlink()
            or not path.is_file()
            or Path(module.__file__).resolve() != path.resolve()
        ):
            raise ValueError(
                f"Loaded calculation owner differs from selected checkout: {name}"
            )
        result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def _outward(value: Fraction, *, upper: bool) -> float:
    """Round an exact rational to a binary64 value outside the interval."""
    return math.nextafter(float(value), math.inf if upper else -math.inf)


def build(repository: Path) -> dict[str, Any]:
    """Build source-bound conditional ranges and explicitly joint witnesses."""
    root = repository.resolve()
    before = _owners(root)
    geometry = paired_sensitivity.diagnostic(
        root, country_weights=True, cereal_components=True
    )
    source_pins = {
        **geometry["input_sha256"],
        **geometry["published_source_sha256"],
        **geometry["country_weighted"]["boundary_sha256"],
    }
    evidence = paired_source_evidence.build_evidence(root)
    areas = geometry["country_weighted"]["cell_areas"]
    centers = {
        (cell.grid_id, f"{cell.younger_bp}-{cell.older_bp} BP"): (
            cell.longitude,
            cell.latitude,
        )
        for cell in inputs.load_cells(root)
    }
    rows = []
    totals: dict[str, dict[str, list[Fraction]]] = {
        name: {window: [Fraction(), Fraction()] for window in _WINDOWS}
        for name in _GROUPS
    }
    area_by_grid: dict[str, Fraction] = {}
    for row in evidence.rows:
        area = areas[row.grid_id]
        whole = Fraction.from_float(area["whole_m2"])
        represented = Fraction.from_float(area["represented_m2"])
        if whole <= 0 or not 0 < represented <= whole:
            raise ValueError("Source area cannot define a represented fraction")
        if row.grid_id in area_by_grid and area_by_grid[row.grid_id] != represented:
            raise ValueError("Area changes between paired windows")
        area_by_grid[row.grid_id] = represented
        fraction = represented / whole
        native = {
            key: Fraction(row.values[key]) / 100
            for key in ("OL", "AL", "Secale", "Cerealia.t")
        }
        shares = (
            native["Secale"],
            native["AL"] - native["Secale"],
            native["OL"] - native["AL"],
        )
        if any(share < 0 for share in shares) or sum(shares, Fraction()) > 1:
            raise ValueError("Native component hierarchy is inconsistent")
        groups: dict[str, Any] = {}
        for name, members in _GROUPS.items():
            share = sum((shares[index] for index in members), Fraction())
            low, high = country_allocation.bounds(share, fraction)
            witnesses = [
                country_allocation.group_witness(
                    shares, fraction, members, maximum=maximum
                )
                for maximum in (False, True)
            ]
            for expected, witness in zip((low, high), witnesses, strict=True):
                country_allocation.validate_joint(shares, fraction, witness)
                if sum((witness[index] for index in members), Fraction()) != expected:
                    raise ValueError("Group witness does not attain the endpoint")
            groups[name] = {
                "whole_cell_share": str(share),
                "mass_bounds": [str(low), str(high)],
                "joint_witnesses": [
                    [str(value) for value in witness] for witness in witnesses
                ],
            }
            totals[name][row.window][0] += whole * low
            totals[name][row.window][1] += whole * high
        rows.append(
            {
                "grid_id": row.grid_id,
                "window": row.window,
                "latitude": row.latitude,
                "longitude": centers[(row.grid_id, row.window)][0],
                "source_mean_locator": row.mean_locator,
                "source_quality_locator": row.quality_locator,
                "source_values_percent": row.values,
                "whole_area_m2_binary64": area["whole_m2"].hex(),
                "represented_area_m2_binary64": area["represented_m2"].hex(),
                "disjoint_categories": ["Secale", "AL minus Secale", "OL minus AL"],
                "other_cereal_rounding_difference_pp": str(
                    (native["AL"] - native["Secale"] - native["Cerealia.t"]) * 100
                ),
                "groups": groups,
            }
        )
    if len(rows) != 16 or set(area_by_grid) != set(paired_source_evidence.GRIDS):
        raise ValueError("Paired eight-cell source frame differs")
    denominator = sum(area_by_grid.values(), Fraction())
    result = {}
    for name, windows in totals.items():
        old, new = (windows[window] for window in _WINDOWS)
        result[name] = {
            "older_bounds_pp": [
                _outward(old[0] * 100 / denominator, upper=False),
                _outward(old[1] * 100 / denominator, upper=True),
            ],
            "younger_bounds_pp": [
                _outward(new[0] * 100 / denominator, upper=False),
                _outward(new[1] * 100 / denominator, upper=True),
            ],
            "change_bounds_pp": [
                _outward((new[0] - old[1]) * 100 / denominator, upper=False),
                _outward((new[1] - old[0]) * 100 / denominator, upper=True),
            ],
        }
    if _owners(root) != before:
        raise ValueError("Calculation owner changed during analysis")
    for name, expected in source_pins.items():
        with (root / name).open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError("A source changed during allocation analysis")
    return {
        "schema": "swedish-country-cell-allocation.v1",
        "owner_sha256": before,
        "source_hashes": geometry["published_source_sha256"],
        "input_hashes": geometry["input_sha256"],
        "boundary_hashes": geometry["country_weighted"]["boundary_sha256"],
        "geometry_runtime": geometry["country_weighted"]["geometry_runtime"],
        "area_method": geometry["country_weighted"]["area_method"],
        "represented_area_m2_exact_binary64_sum": str(denominator),
        "limitation": "Conditional on existing floating-point administrative-polygon areas and rounded whole-cell modeled percentages; no geometric error bound, land-only mask or temporal dependence restriction is established.",
        "rows": rows,
        "results": result,
    }


def main() -> None:
    """Write an auditable source-bound allocation result to standard output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.repository), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
