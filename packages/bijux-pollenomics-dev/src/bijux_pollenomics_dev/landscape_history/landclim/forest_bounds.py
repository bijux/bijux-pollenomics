"""Bound changes in the tree-associated proxy under ambiguous Betula."""

from collections.abc import Iterable
from math import fsum, isfinite
from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from .inputs import CellWindow


class Bounds(TypedDict):
    """Area-weighted change bounds in percentage points."""

    shared_fraction_pp: tuple[float, float]
    independent_fractions_pp: tuple[float, float]


def bound_changes(rows: Iterable[tuple[float, float, float, float, float]]) -> Bounds:
    """Bound changes for area, other-tree covers and Betula covers at two dates."""
    cells = list(rows)
    if not cells or any(
        not all(isfinite(v) for v in row)
        or row[0] <= 0
        or not (0 <= row[1] <= 100 and 0 <= row[2] <= 100)
        or not (0 <= row[3] <= 100 - row[1] and 0 <= row[4] <= 100 - row[2])
        for row in cells
    ):
        raise ValueError("Invalid area or modeled tree and Betula covers")
    area = fsum(row[0] for row in cells)
    base = fsum(w * (after - before) for w, before, after, _, _ in cells)
    shared_low = fsum(w * min(after - before, 0) for w, _, _, before, after in cells)
    shared_high = fsum(w * max(after - before, 0) for w, _, _, before, after in cells)
    earlier = fsum(w * before for w, _, _, before, _ in cells)
    later = fsum(w * after for w, _, _, _, after in cells)
    return {
        "shared_fraction_pp": ((base + shared_low) / area, (base + shared_high) / area),
        "independent_fractions_pp": ((base - earlier) / area, (base + later) / area),
    }


def summarize_bounds(
    cells: tuple["CellWindow", ...], first: tuple[int, int], second: tuple[int, int]
) -> list[dict[str, Any]]:
    """Bound each fixed recent latitude-band cohort using source taxon covers."""
    from .aggregation import cell_area_km2
    from .classification import GROUPS
    from .turnover import summarize_turnover

    lookup = {(cell.grid_id, (cell.younger_bp, cell.older_bp)): cell for cell in cells}
    taxa = tuple(
        taxon
        for group in ("conifers", "broadleaved_trees")
        for taxon in GROUPS[group]
        if taxon != "Betula"
    )
    result = []
    for row in summarize_turnover(cells, first, second):
        values = []
        for grid in row["grid_ids"]:
            before = lookup[grid, first]
            after = lookup[grid, second]
            values.append(
                (
                    cell_area_km2(before.latitude),
                    fsum(before.estimates[t] for t in taxa),
                    fsum(after.estimates[t] for t in taxa),
                    before.estimates["Betula"],
                    after.estimates["Betula"],
                )
            )
        result.append(
            {
                "south_latitude": row["south_latitude"],
                "north_latitude": row["north_latitude"],
                "grid_ids": row["grid_ids"],
                "selected_area_km2": row["selected_area_km2"],
                "reason": row["reason"],
                "bounds": bound_changes(values) if values else None,
            }
        )
    return result


def main() -> None:
    """Reconcile and print seven recent source-based band contrasts."""
    import argparse
    import hashlib
    import json
    from pathlib import Path

    from .inputs import SOURCE_PATHS, WINDOWS, load_cells
    from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells
    from .turnover import calculation_pins

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    root = parser.parse_args().repository.resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)
    own_path = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/forest_bounds.py"

    def pins() -> dict[str, str]:
        return {
            path: hashlib.sha256((root / path).read_bytes()).hexdigest()
            for path in paths
        }

    source = pins()
    code = calculation_pins(root)
    own_digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if hashlib.sha256((root / own_path).read_bytes()).hexdigest() != own_digest:
        raise ValueError("Runtime forest bounds source differs from repository")
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    transitions = [
        {
            "older_bp": WINDOWS[i + 1],
            "younger_bp": WINDOWS[i],
            "bands": summarize_bounds(cells, WINDOWS[i + 1], WINDOWS[i]),
        }
        for i in range(7)
    ]
    if (
        source != pins()
        or code != calculation_pins(root)
        or hashlib.sha256((root / own_path).read_bytes()).hexdigest() != own_digest
    ):
        raise ValueError("Source bytes changed during execution")
    print(
        json.dumps(
            {
                "source": "10.1594/PANGAEA.937075",
                "source_sha256": source,
                "calculation_sha256": {**code, own_path: own_digest},
                "transitions": transitions,
            },
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
