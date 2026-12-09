"""Bound eligible modeled cover from the high-quality subset alone."""

from collections.abc import Iterable
from math import fsum, isfinite
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from .inputs import CellWindow


class MetricBounds(TypedDict):
    """Marginal bounds and descriptive means in percent cover."""

    bounds: tuple[float, float]
    high_mean: float | None
    all_mean: float


class QualityBounds(TypedDict):
    """Eligible-area fraction and marginal cover bounds."""

    high_area_fraction: float
    OL: MetricBounds
    AL: MetricBounds


class QualityBand(TypedDict):
    """Area and membership of one source-window latitude band."""

    south_latitude: int
    north_latitude: int
    eligible_grid_ids: list[str]
    high_grid_ids: list[str]
    normalized_weights: dict[str, float]
    excluded_grid_ids: list[str]
    eligible_area_km2: float
    excluded_area_km2: float
    bounds: QualityBounds | None


def bound_quality(rows: Iterable[tuple[float, bool, float, float]]) -> QualityBounds:
    """Use high-cell values and arbitrary nested covers on remaining cells."""
    cells = list(rows)
    if not cells or any(
        not all(isfinite(v) for v in (w, ol, al))
        or w <= 0
        or not isinstance(high, bool)
        or not 0 <= al <= ol <= 100
        for w, high, ol, al in cells
    ):
        raise ValueError("Expected positive areas and nested modeled AL and OL")
    area = fsum(w for w, _, _, _ in cells)
    high_area = fsum(w for w, high, _, _ in cells if high)

    def metric(index: int) -> MetricBounds:
        """Compute one marginal interval with the same eligible denominator."""
        known = fsum(row[0] * row[index] for row in cells if row[1])
        total = fsum(row[0] * row[index] for row in cells)
        return {
            "bounds": (known / area, (known + 100 * (area - high_area)) / area),
            "high_mean": known / high_area if high_area else None,
            "all_mean": total / area,
        }

    return {"high_area_fraction": high_area / area, "OL": metric(2), "AL": metric(3)}


def summarize_quality(
    cells: tuple["CellWindow", ...], window: tuple[int, int]
) -> list[QualityBand]:
    """Report five bands, including excluded geography and empty populations."""
    from .aggregation import band_index, cell_area_km2

    result: list[QualityBand] = []
    for band in range(5):
        members = [
            c
            for c in cells
            if (c.younger_bp, c.older_bp) == window
            and band_index(c.latitude, 5) == band
        ]
        eligible = [c for c in members if c.status == "eligible"]
        if any(c.quality not in ("high", "low") for c in eligible):
            raise ValueError("Eligible cells require a known quality class")
        values = [
            (
                cell_area_km2(c.latitude),
                c.quality == "high",
                c.estimates["OL"],
                c.estimates["AL"],
            )
            for c in eligible
        ]
        result.append(
            {
                "south_latitude": 55 + 3 * band,
                "north_latitude": 58 + 3 * band,
                "eligible_grid_ids": sorted(c.grid_id for c in eligible),
                "normalized_weights": {
                    c.grid_id: cell_area_km2(c.latitude)
                    / fsum(row[0] for row in values)
                    for c in eligible
                },
                "high_grid_ids": sorted(
                    c.grid_id for c in eligible if c.quality == "high"
                ),
                "excluded_grid_ids": sorted(
                    c.grid_id for c in members if c.status != "eligible"
                ),
                "eligible_area_km2": fsum(row[0] for row in values),
                "excluded_area_km2": fsum(
                    cell_area_km2(c.latitude) for c in members if c.status != "eligible"
                ),
                "bounds": bound_quality(values) if values else None,
            }
        )
    return result


def main() -> None:
    """Reconcile published inputs and print each band and source window."""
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
    own_path = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/quality_bounds.py"

    def pins() -> dict[str, str]:
        """Capture the exact source inputs consumed by this calculation."""
        return {
            path: hashlib.sha256((root / path).read_bytes()).hexdigest()
            for path in paths
        }

    source = pins()
    code = calculation_pins(root)
    own = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if hashlib.sha256((root / own_path).read_bytes()).hexdigest() != own:
        raise ValueError("Runtime quality bounds source differs from repository")
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    rows = [
        {"window_bp": window, "bands": summarize_quality(cells, window)}
        for window in WINDOWS
    ]
    if (
        source != pins()
        or code != calculation_pins(root)
        or hashlib.sha256((root / own_path).read_bytes()).hexdigest() != own
    ):
        raise ValueError("Source bytes changed during execution")
    print(
        json.dumps(
            {
                "source": "10.1594/PANGAEA.937075",
                "source_sha256": source,
                "calculation_sha256": {**code, own_path: own},
                "windows": rows,
            },
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
