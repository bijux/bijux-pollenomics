"""Measure fixed-cohort turnover under prespecified latitude translations."""

from __future__ import annotations

from math import fsum
from typing import Any, cast

from .aggregation import cell_area_km2
from .classification import GROUPS, classify_means
from .inputs import WINDOWS, CellWindow

SHIFTS = (-0.5, -0.25, 0.0, 0.25, 0.5)


def sensitivity(cells: tuple[CellWindow, ...]) -> list[dict[str, Any]]:
    """Compare translated half-open bands using the same eight-window cohort."""
    lookup = {(c.grid_id, (c.younger_bp, c.older_bp)): c for c in cells}
    if len(lookup) != len(cells):
        raise ValueError("Duplicate grid/window")
    centers: dict[str, tuple[float, float]] = {}
    support: dict[str, set[tuple[int, int]]] = {}
    for cell in cells:
        center = (cell.longitude, cell.latitude)
        if cell.grid_id in centers and centers[cell.grid_id] != center:
            raise ValueError("Grid center changes between windows")
        centers[cell.grid_id] = center
        if cell.status == "eligible":
            support.setdefault(cell.grid_id, set()).add(
                (cell.younger_bp, cell.older_bp)
            )
    fixed = sorted(
        grid for grid, windows in support.items() if set(WINDOWS[:8]) <= windows
    )
    baseline = {grid for grid in fixed if 58 <= centers[grid][1] < 61}
    rows = []
    for shift in SHIFTS:
        selected = [
            grid for grid in fixed if 58 + shift <= centers[grid][1] < 61 + shift
        ]
        weights = [cell_area_km2(centers[grid][1]) for grid in selected]
        vectors = []
        for grid in selected:
            before = classify_means(lookup[grid, WINDOWS[1]].estimates)
            after = classify_means(lookup[grid, WINDOWS[0]].estimates)
            vectors.append(
                [
                    float(cast(float, after[key])) - float(cast(float, before[key]))
                    for key in GROUPS
                ]
            )
        total = fsum(weights)
        within = (
            fsum(
                w * fsum(abs(x) for x in vector) / 2
                for w, vector in zip(weights, vectors, strict=True)
            )
            / total
            if total
            else None
        )
        between = (
            fsum(
                abs(
                    fsum(
                        w * vector[i]
                        for w, vector in zip(weights, vectors, strict=True)
                    )
                )
                for i in range(len(GROUPS))
            )
            / (2 * total)
            if total
            else None
        )
        rows.append(
            {
                "shift_degrees": shift,
                "south_latitude": 58 + shift,
                "north_latitude": 61 + shift,
                "grid_ids": selected,
                "entrants": sorted(set(selected) - baseline),
                "leavers": sorted(baseline - set(selected)),
                "area_weights_km2": dict(zip(selected, weights, strict=True)),
                "selected_area_km2": total,
                "within_cell_pp": within,
                "band_mean_pp": between,
                "cancellation_pp": within - between
                if within is not None and between is not None
                else None,
                "reason": "" if selected else "no_common_valid_cohort",
            }
        )
    return rows


def main() -> None:
    """Reconcile public source cells and print the prespecified sensitivity."""
    import argparse
    import hashlib
    import json
    from pathlib import Path

    from .inputs import SOURCE_PATHS, load_cells
    from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells
    from .turnover import calculation_pins

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    root = parser.parse_args().repository.resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)

    def pins() -> dict[str, str]:
        return {
            str(path): hashlib.sha256((root / path).read_bytes()).hexdigest()
            for path in paths
        }

    before = pins()
    calculation = calculation_pins(root)
    own = Path(__file__).read_bytes()
    name = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/latitude_boundary.py"
    if (root / name).read_bytes() != own:
        raise ValueError("Runtime source differs from repository")
    calculation[name] = hashlib.sha256(own).hexdigest()
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    rows = sensitivity(cells)
    if (
        pins() != before
        or calculation_pins(root) != {k: v for k, v in calculation.items() if k != name}
        or (root / name).read_bytes() != own
    ):
        raise ValueError("Source bytes changed during execution")
    print(
        json.dumps(
            {
                "source": "10.1594/PANGAEA.937075",
                "source_sha256": before,
                "calculation_sha256": calculation,
                "older_bp": WINDOWS[1],
                "younger_bp": WINDOWS[0],
                "groups": GROUPS,
                "bands": rows,
            },
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
