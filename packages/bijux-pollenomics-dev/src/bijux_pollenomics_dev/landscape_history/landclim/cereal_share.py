"""Compare two cereal fractions on the same positive-open-land cells."""

from collections.abc import Iterable
import argparse
import hashlib
import json
from pathlib import Path
from typing import Any
from math import fsum, isfinite
from typing import TypedDict


class Shares(TypedDict):
    """Area and fractions conditional on positive published open land."""

    positive_denominator_area_km2: float
    zero_denominator_area_km2: float
    ratio_of_weighted_covers_percent: float | None
    weighted_mean_cell_ratio_percent: float | None


def summarize(rows: Iterable[tuple[float, float, float]]) -> Shares:
    """Summarize (full-cell area, modeled OL, modeled AL) on positive OL."""
    data = list(rows)
    if any(
        not all(isfinite(v) for v in row)
        or row[0] <= 0
        or not 0 <= row[2] <= row[1] <= 100
        for row in data
    ):
        raise ValueError("Invalid area or nested modeled cover")
    positive = [(w, ol, al) for w, ol, al in data if ol > 0]
    area = fsum(w for w, _, _ in positive)
    return {
        "positive_denominator_area_km2": area,
        "zero_denominator_area_km2": fsum(w for w, ol, _ in data if ol == 0),
        "ratio_of_weighted_covers_percent": (
            100
            * fsum(w * al for w, _, al in positive)
            / fsum(w * ol for w, ol, _ in positive)
            if positive
            else None
        ),
        "weighted_mean_cell_ratio_percent": (
            100 * fsum(w * al / ol for w, ol, al in positive) / area
            if positive
            else None
        ),
    }


def report(repository: Path) -> list[dict[str, Any]]:
    """Reconcile published cells and return recent fixed-cohort fractions."""
    from .aggregation import cell_area_km2
    from .indicators.analysis import derive_rows
    from .indicators.inputs import BASE_CSV, BASE_SHA256, read_base_rows
    from .inputs import SOURCE_PATHS, WINDOWS, load_cells
    from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells

    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT, BASE_CSV)

    def pins() -> dict[str, str]:
        return {
            name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
            for name in paths
        }

    before = pins()
    baseline = repository / BASE_CSV
    if hashlib.sha256(baseline.read_bytes()).hexdigest() != BASE_SHA256:
        raise ValueError("Frozen baseline identity changed")
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    derived = derive_rows(cells, read_base_rows(baseline))
    lookup = {(c.grid_id, c.younger_bp, c.older_bp): c for c in cells}
    result = []
    for row in derived:
        window = (row["younger_bp"], row["older_bp"])
        if not (
            row["band_count"] == 5
            and row["policy"] == "fixed_recent"
            and row["weighting"] == "area"
            and window in WINDOWS[:8]
        ):
            continue
        selected = [lookup[grid, *window] for grid in row["grid_ids"]]
        values = [
            (cell_area_km2(c.latitude), c.estimates["OL"], c.estimates["AL"])
            for c in selected
        ]
        result.append(
            {
                "band_index": row["band_index"],
                "window": row["source_window"],
                "grid_ids": row["grid_ids"],
                "excluded_grid_ids": row["excluded_grid_ids"],
                "excluded_area_km2": row["total_area_km2"] - row["selected_area_km2"],
                **summarize(values),
            }
        )
    if before != pins():
        raise ValueError("Source identity changed during reading")
    return result


def main() -> None:
    """Print source-checked fixed-cohort results as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.repository), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
