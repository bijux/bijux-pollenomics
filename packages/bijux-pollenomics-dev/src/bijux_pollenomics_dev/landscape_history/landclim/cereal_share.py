"""Compare two cereal fractions on the same positive-open-land cells."""

import argparse
from collections.abc import Iterable
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from math import isfinite
from numbers import Real
from pathlib import Path
import sys
from typing import Any, TypedDict


class Shares(TypedDict):
    """Area and fractions conditional on positive published open land."""

    positive_denominator_area_km2: float
    zero_denominator_area_km2: float
    ratio_of_weighted_covers_percent: float | None
    weighted_mean_cell_ratio_percent: float | None


def _finite_scalar(value: object) -> bool:
    """Admit real/Decimal cover inputs without treating truth values as measures."""
    return (
        not isinstance(value, bool)
        and isinstance(value, (Real, Decimal))
        and isfinite(value)
    )


def summarize(rows: Iterable[tuple[float, float, float]]) -> Shares:
    """Summarize (full-cell area, modeled OL, modeled AL) on positive OL."""
    data = list(rows)
    if any(
        not all(_finite_scalar(v) for v in row)
        or row[0] <= 0
        or not 0 <= row[2] <= row[1] <= 100
        for row in data
    ):
        raise ValueError("Invalid area or nested modeled cover")
    positive = [(w, ol, al) for w, ol, al in data if ol > 0]

    def ratio(value: float) -> Fraction:
        try:
            return Fraction(value)
        except TypeError:
            numerator, denominator = value.as_integer_ratio()
            return Fraction(numerator, denominator)

    exact = [(ratio(w), ratio(ol), ratio(al)) for w, ol, al in positive]

    def percentage(value: Fraction) -> float:
        result = float(100 * value)
        if value > 0 and result == 0:
            raise ValueError("Positive modeled percentage is not representable")
        return result

    weighted_open = sum((w * ol for w, ol, _ in exact), Fraction(0))
    weighted_cereal = sum((w * al for w, _, al in exact), Fraction(0))
    weighted_cell_ratios = sum((w * al / ol for w, ol, al in exact), Fraction(0))
    exact_area = sum((w for w, _, _ in exact), Fraction(0))
    exact_zero_area = sum((ratio(w) for w, ol, _ in data if ol == 0), Fraction(0))

    def represented_area(value: Fraction) -> float:
        try:
            result = float(value)
        except OverflowError as exc:
            raise ValueError("Total modeled area is not representable") from exc
        if value > 0 and result == 0:
            raise ValueError("Total modeled area is not representable")
        return result

    area = represented_area(exact_area)
    zero_area = represented_area(exact_zero_area)
    return {
        "positive_denominator_area_km2": area,
        "zero_denominator_area_km2": zero_area,
        "ratio_of_weighted_covers_percent": (
            percentage(weighted_cereal / weighted_open) if positive else None
        ),
        "weighted_mean_cell_ratio_percent": (
            percentage(weighted_cell_ratios / exact_area) if positive else None
        ),
    }


def calculation_pins(repository: Path) -> dict[str, str]:
    """Bind loaded scientific code to the selected checkout by its bytes."""
    prefixes = (
        "bijux_pollenomics_dev.landscape_history.landclim",
        "bijux_pollenomics.collection",
        "bijux_pollenomics.core",
        "bijux_pollenomics.reporting.modeled_context",
    )
    modules = [
        (
            "bijux_pollenomics_dev.landscape_history.landclim.cereal_share",
            Path(__file__),
        )
    ]
    for name, module in tuple(sys.modules.items()):
        if not any(
            name == prefix or name.startswith(prefix + ".") for prefix in prefixes
        ):
            continue
        if name.endswith(".cereal_share"):
            continue
        location = getattr(module, "__file__", None)
        if location is None:
            raise ValueError(f"Calculation source unavailable: {name}")
        modules.append((name, Path(location)))
    pins = {}
    for name, location in modules:
        package = (
            "bijux-pollenomics-dev"
            if name.startswith("bijux_pollenomics_dev.")
            else "bijux-pollenomics"
        )
        relative = Path(*name.split("."))
        if location.name == "__init__.py":
            relative = relative / "__init__.py"
        else:
            relative = relative.with_suffix(".py")
        expected = repository / "packages" / package / "src" / relative
        try:
            actual_hash = hashlib.sha256(location.read_bytes()).hexdigest()
            expected_hash = hashlib.sha256(expected.read_bytes()).hexdigest()
        except OSError as exc:
            raise ValueError(f"Calculation source unavailable: {name}") from exc
        if actual_hash != expected_hash:
            raise ValueError(f"Calculation source differs: {name}")
        pins[name] = actual_hash
    return pins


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
    calculation_before = calculation_pins(repository)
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
    calculation_after = calculation_pins(repository)
    if any(
        calculation_after.get(name) != digest
        for name, digest in calculation_before.items()
    ):
        raise ValueError("Calculation source changed during reading")
    return result


def main() -> None:
    """Print source-checked fixed-cohort results as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.repository), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
