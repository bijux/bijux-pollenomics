"""Bound changes in the tree-associated proxy under ambiguous Betula."""

from collections.abc import Iterable
from decimal import Decimal
from fractions import Fraction
from math import fsum, inf, isfinite, nextafter
from numbers import Real
from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from .inputs import CellWindow


class Bounds(TypedDict):
    """Area-weighted change bounds in percentage points."""

    shared_fraction_pp: tuple[float, float]
    independent_fractions_pp: tuple[float, float]


def bound_changes(rows: Iterable[tuple[float, float, float, float, float]]) -> Bounds:
    """Enclose bounds for represented areas and covers at two dates."""
    cells = list(rows)
    if not cells or any(
        not all(
            not isinstance(v, bool)
            and isinstance(v, (int, float, Real, Decimal))
            and isfinite(v)
            for v in row
        )
        or row[0] <= 0
        or not (0 <= row[1] <= 100 and 0 <= row[2] <= 100)
        or not (0 <= row[3] <= 100 - row[1] and 0 <= row[4] <= 100 - row[2])
        for row in cells
    ):
        raise ValueError("Invalid area or modeled tree and Betula covers")

    def ratio(value: float) -> Fraction:
        try:
            return Fraction(value)
        except TypeError:
            numerator, denominator = value.as_integer_ratio()
            return Fraction(numerator, denominator)

    exact = [tuple(ratio(value) for value in row) for row in cells]
    if any(
        before + earlier > 100 or after + later > 100
        for _, before, after, earlier, later in exact
    ):
        raise ValueError("Invalid area or modeled tree and Betula covers")
    zero = Fraction(0)
    area = sum((row[0] for row in exact), zero)
    base = sum((w * (after - before) for w, before, after, _, _ in exact), zero)
    shared_low = sum(
        (w * min(after - before, zero) for w, _, _, before, after in exact), zero
    )
    shared_high = sum(
        (w * max(after - before, zero) for w, _, _, before, after in exact), zero
    )
    earlier = sum((w * before for w, _, _, before, _ in exact), zero)
    later = sum((w * after for w, _, _, _, after in exact), zero)

    def outward(value: Fraction, *, lower: bool) -> float:
        rounded = float(value)
        if Fraction(rounded) > value if lower else Fraction(rounded) < value:
            return nextafter(rounded, -inf if lower else inf)
        return rounded

    return {
        "shared_fraction_pp": (
            outward((base + shared_low) / area, lower=True),
            outward((base + shared_high) / area, lower=False),
        ),
        "independent_fractions_pp": (
            outward((base - earlier) / area, lower=True),
            outward((base + later) / area, lower=False),
        ),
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
