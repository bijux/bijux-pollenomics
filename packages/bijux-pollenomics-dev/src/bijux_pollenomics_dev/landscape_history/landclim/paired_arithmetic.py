"""Check weighted modeled-cover contrasts on one exact represented population."""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from math import isfinite
from pathlib import Path
from typing import Any

from .aggregation import BAND_COUNTS, band_index, cell_area_km2
from .classification import classify_means
from .inputs import SOURCE, CellWindow, load_cells
from .paired_sensitivity import OLDER, YOUNGER, diagnostic

Pair = tuple[str, float, float]
TOLERANCE_PP = Fraction(1, 10**10)
_DECIMAL_PLACES = 12


def _represented(rows: Sequence[Pair]) -> dict[str, tuple[Fraction, Fraction]]:
    accepted = {}
    for grid, weight, cover in rows:
        if not grid or grid in accepted:
            raise ValueError("Missing or duplicate grid in matched arithmetic")
        if not isfinite(weight) or weight < 0 or not isfinite(cover):
            raise ValueError(
                "Matched arithmetic requires finite cover and nonnegative weights"
            )
        accepted[grid] = (Fraction(weight), Fraction(cover))
    return accepted


def _enclose(value: Fraction) -> list[str]:
    scale = 10**_DECIMAL_PLACES
    scaled = value * scale
    lower, remainder = divmod(scaled.numerator, scaled.denominator)
    upper = lower + bool(remainder)
    return [
        format(Decimal(bound).scaleb(-_DECIMAL_PLACES), "f") for bound in (lower, upper)
    ]


def verify_matched_arithmetic(
    older: Sequence[Pair],
    younger: Sequence[Pair],
    reported_change: float | None,
    reported_exclusions: Mapping[str, float],
    *,
    reported_means: tuple[float | None, float | None],
) -> dict[str, object]:
    """Verify the paired identity and each eligible one-grid exclusion.

    Each row names its modeled grid, represented area and percent cover. The
    arithmetic is exact for the supplied values, including binary64 weights.
    The decimal bounds do not qualify area generation or modeled cover.
    """
    before = _represented(older)
    after = _represented(younger)
    if before.keys() != after.keys():
        raise ValueError("Matched arithmetic supports differ between windows")
    if not before:
        if (
            reported_change is not None
            or reported_exclusions
            or reported_means != (None, None)
        ):
            raise ValueError("Empty matched support has a numerical contrast")
        return {"matched_change_pp": None, "leave_one_out_change_pp": {}}
    if any(weight != after[grid][0] for grid, (weight, _) in before.items()):
        raise ValueError("Matched arithmetic weights differ between windows")

    total_weight = sum(weight for weight, _ in before.values())
    if total_weight <= 0:
        raise ValueError("Matched arithmetic requires a positive total weight")
    older_sum = sum(weight * cover for weight, cover in before.values())
    younger_sum = sum(weight * cover for weight, cover in after.values())
    changes = {
        grid: weight * (after[grid][1] - cover)
        for grid, (weight, cover) in before.items()
    }
    total_change = sum(changes.values())
    change = Fraction(total_change) / total_weight
    mean_before = Fraction(older_sum) / total_weight
    mean_after = Fraction(younger_sum) / total_weight
    if change != mean_after - mean_before:
        raise ValueError("Matched means and paired differences disagree")
    if any(
        observed is None
        or not isfinite(observed)
        or abs(Fraction(observed) - expected) > TOLERANCE_PP
        for observed, expected in zip(
            reported_means, (mean_before, mean_after), strict=True
        )
    ):
        raise ValueError(
            "Reported matched endpoint means differ from exact represented arithmetic"
        )
    if (
        reported_change is None
        or not isfinite(reported_change)
        or abs(Fraction(reported_change) - change) > TOLERANCE_PP
    ):
        raise ValueError(
            "Reported matched change differs from exact represented arithmetic"
        )

    exclusions = {
        grid: Fraction(total_change - changes[grid]) / (total_weight - weight)
        for grid, (weight, _) in before.items()
        if total_weight > weight
    }
    if exclusions.keys() != reported_exclusions.keys() or any(
        not isfinite(reported_exclusions[grid])
        or abs(Fraction(reported_exclusions[grid]) - exact) > TOLERANCE_PP
        for grid, exact in exclusions.items()
    ):
        raise ValueError(
            "Reported grid exclusions differ from exact represented arithmetic"
        )
    return {
        "matched_change_pp": _enclose(change),
        "leave_one_out_change_pp": {
            grid: _enclose(exact) for grid, exact in exclusions.items()
        },
    }


def _cover(cell: CellWindow, metric: str) -> float:
    if metric == "rye":
        return cell.estimates["Secale"]
    if metric == "other_cereals":
        return cell.estimates["Cerealia.t"]
    value = classify_means(cell.estimates)[metric]
    if value is None:
        raise ValueError("Matched modeled cover is unavailable")
    return value


def verify_bands(
    cells: tuple[CellWindow, ...],
    bands: Sequence[dict[str, Any]],
    *,
    weights: Mapping[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Check the diagnostic population and values without changing its receipt."""
    by_grid: dict[str, dict[tuple[int, int], CellWindow]] = defaultdict(dict)
    for cell in cells:
        window = (cell.younger_bp, cell.older_bp)
        if window in by_grid[cell.grid_id]:
            raise ValueError("Duplicate source grid/window")
        by_grid[cell.grid_id][window] = cell
    paired = {
        grid: (windows[OLDER], windows[YOUNGER])
        for grid, windows in by_grid.items()
        if all(
            window in windows and windows[window].status == "eligible"
            for window in (OLDER, YOUNGER)
        )
    }

    def area(cell: CellWindow) -> float:
        return (
            cell_area_km2(cell.latitude) if weights is None else weights[cell.grid_id]
        )

    expected_bands = {(count, index) for count in BAND_COUNTS for index in range(count)}
    reported_bands = [(band["band_count"], band["band_index"]) for band in bands]
    if (
        len(reported_bands) != len(expected_bands)
        or set(reported_bands) != expected_bands
    ):
        raise ValueError("Matched band roster differs from the declared layouts")
    verified = []
    for band in bands:
        count, index = band["band_count"], band["band_index"]
        grids = sorted(
            grid
            for grid, (older, _) in paired.items()
            if band_index(older.latitude, count) == index
        )
        if grids != band["matched_grid_ids"] or any(
            (paired[grid][0].latitude, paired[grid][0].longitude)
            != (paired[grid][1].latitude, paired[grid][1].longitude)
            for grid in grids
        ):
            raise ValueError("Matched grid/window support differs from the source")
        metrics = {}
        for metric, reported in band["metrics"].items():
            endpoints = [
                [
                    (grid, area(paired[grid][i]), _cover(paired[grid][i], metric))
                    for grid in grids
                ]
                for i in (0, 1)
            ]
            metrics[metric] = verify_matched_arithmetic(
                endpoints[0],
                endpoints[1],
                reported["matched_change_pp"],
                reported["leave_one_out_change_pp"],
                reported_means=(
                    reported["matched_older_mean"],
                    reported["matched_younger_mean"],
                ),
            )
        verified.append(
            {
                "band_count": count,
                "band_index": index,
                "matched_grid_ids": grids,
                "fixed_recent_status": band["fixed_recent_status"],
                "metrics": metrics,
            }
        )
    return verified


def verify_source_contrasts(
    repository: Path, *, country_weights: bool
) -> dict[str, Any]:
    """Qualify the emitted whole-cell and optional represented-area contrasts."""
    report = diagnostic(
        repository, cereal_components=True, country_weights=country_weights
    )
    source = repository / SOURCE
    expected_source = report["input_sha256"][SOURCE]
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected_source:
        raise ValueError("Modeled cover changed after paired diagnostic")
    cells = load_cells(repository)
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected_source:
        raise ValueError("Modeled cover changed during exact arithmetic verification")
    result = {
        "schema_version": "landclim-represented-matched-arithmetic.v1",
        "source_sha256": expected_source,
        "diagnostic_sha256": hashlib.sha256(
            json.dumps(report, sort_keys=True, allow_nan=False).encode()
        ).hexdigest(),
        "diagnostic_owner_sha256": report["calculation_sha256"],
        "verification_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "whole_cell": verify_bands(cells, report["bands"]),
    }
    if country_weights:
        represented = report["country_weighted"]
        result["country_weighted"] = verify_bands(
            cells,
            represented["bands"],
            weights={
                grid: row["represented_m2"]
                for grid, row in represented["cell_areas"].items()
            },
        )
    return result


def main() -> None:
    """Write a bounded exact arithmetic receipt to stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--country-weights", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            verify_source_contrasts(
                args.repository, country_weights=args.country_weights
            ),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
