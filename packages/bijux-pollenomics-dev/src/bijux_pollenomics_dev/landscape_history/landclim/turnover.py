"""Compare modeled cover changes before and after spatial averaging."""

from __future__ import annotations

import hashlib
from math import fsum
from pathlib import Path
from typing import Any, cast

from .aggregation import band_index, cell_area_km2
from .classification import GROUPS, classify_means
from .inputs import WINDOWS, CellWindow


def _spatial_cancellation(
    vectors: list[list[float]], weights: list[float], total: float
) -> float | None:
    """Compute cancellation without subtracting separately rounded summaries."""
    if not total:
        return None
    # For each component, (sum |x| - |sum x|) / 2 equals the
    # smaller of its positive and negative weighted totals.
    return (
        fsum(
            min(
                fsum(w * max(v[i], 0.0) for w, v in zip(weights, vectors, strict=True)),
                fsum(
                    w * max(-v[i], 0.0) for w, v in zip(weights, vectors, strict=True)
                ),
            )
            for i in range(len(GROUPS))
        )
        / total
    )


def summarize_turnover(
    cells: tuple[CellWindow, ...], first: tuple[int, int], second: tuple[int, int]
) -> list[dict[str, Any]]:
    """Compare the two changes on the same eight-window, full-cell cohort."""
    if first not in WINDOWS[:8] or second not in WINDOWS[:8] or first == second:
        raise ValueError("Two distinct recent source windows are required")
    lookup = {(c.grid_id, (c.younger_bp, c.older_bp)): c for c in cells}
    if len(lookup) != len(cells):
        raise ValueError("Duplicate grid/window")
    support: dict[str, set[tuple[int, int]]] = {}
    centers: dict[str, tuple[float, float]] = {}
    for c in cells:
        center = (c.longitude, c.latitude)
        if c.grid_id in centers and centers[c.grid_id] != center:
            raise ValueError("Grid center changes between windows")
        centers[c.grid_id] = center
        if c.status == "eligible":
            support.setdefault(c.grid_id, set()).add((c.younger_bp, c.older_bp))
    fixed = sorted(
        grid for grid, windows in support.items() if set(WINDOWS[:8]) <= windows
    )
    rows = []
    for index in range(5):
        selected = [grid for grid in fixed if band_index(centers[grid][1], 5) == index]
        vectors = []
        weights = []
        for grid in selected:
            before = classify_means(lookup[grid, first].estimates)
            after = classify_means(lookup[grid, second].estimates)
            vectors.append(
                [
                    float(cast(float, after[key])) - float(cast(float, before[key]))
                    for key in GROUPS
                ]
            )
            weights.append(cell_area_km2(centers[grid][1]))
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
                abs(fsum(w * v[i] for w, v in zip(weights, vectors, strict=True)))
                for i in range(len(GROUPS))
            )
            / (2 * total)
            if total
            else None
        )
        cancellation = _spatial_cancellation(vectors, weights, total)
        rows.append(
            {
                "south_latitude": 55 + 3 * index,
                "north_latitude": 58 + 3 * index,
                "count": len(selected),
                "grid_ids": selected,
                "selected_area_km2": total,
                "within_cell_pp": within,
                "band_mean_pp": between,
                "cancellation_pp": cancellation,
                "reason": "" if selected else "no_common_valid_cohort",
            }
        )
    return rows


def calculation_pins(repository: Path) -> dict[str, str]:
    """Bind selected executed source bytes to the requested checkout."""
    from bijux_pollenomics.reporting.modeled_context import contracts, metric_families

    from . import (
        aggregation,
        classification,
        inputs,
        partition_check,
        source_cohort,
        source_correspondence,
    )

    prefix = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
    sources = {f"{prefix}/turnover.py": Path(__file__)}
    for module in (
        aggregation,
        classification,
        inputs,
        partition_check,
        source_cohort,
        source_correspondence,
    ):
        if module.__file__ is None:
            raise ValueError("Runtime source has no file identity")
        sources[f"{prefix}/{module.__name__.rsplit('.', 1)[-1]}.py"] = Path(
            module.__file__
        )
    for module in (contracts, metric_families, *source_correspondence.SOURCE_MODULES):
        if module.__file__ is None:
            raise ValueError("Runtime source has no file identity")
        relative = module.__name__.replace(".", "/")
        label = (
            f"{relative}/__init__.py"
            if Path(module.__file__).name == "__init__.py"
            else f"{relative}.py"
        )
        sources[f"packages/bijux-pollenomics/src/{label}"] = Path(module.__file__)
    result = {}
    for name, runtime in sources.items():
        digest = hashlib.sha256(runtime.read_bytes()).hexdigest()
        if hashlib.sha256((repository / name).read_bytes()).hexdigest() != digest:
            raise ValueError(
                f"runtime source differs from requested repository: {name}"
            )
        result[name] = digest
    return result


def main() -> None:
    """Reconcile the release, then print the fixed-cohort comparison as JSON."""
    import argparse
    import json

    from .inputs import SOURCE_PATHS, load_cells
    from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    root = args.repository.resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)

    def pins() -> dict[str, str]:
        return {
            str(path): hashlib.sha256((root / path).read_bytes()).hexdigest()
            for path in paths
        }

    before = pins()
    calculation_before = calculation_pins(root)
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    rows = summarize_turnover(cells, WINDOWS[1], WINDOWS[0])
    if pins() != before or calculation_pins(root) != calculation_before:
        raise ValueError("Source bytes changed during execution")
    print(
        json.dumps(
            {
                "source": "10.1594/PANGAEA.937075",
                "source_sha256": before,
                "calculation_sha256": calculation_before,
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
