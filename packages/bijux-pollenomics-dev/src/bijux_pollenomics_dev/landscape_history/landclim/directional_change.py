"""Separate positive and negative modeled cover changes on fixed cells."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from typing import Any, cast

from .aggregation import cell_area_km2
from .classification import GROUPS, classify_means
from .inputs import WINDOWS, CellWindow
from .turnover import calculation_pins, summarize_turnover


def _direction(change: Fraction) -> str:
    """Classify the exact difference of represented group values."""
    return "increase" if change > 0 else "decrease" if change < 0 else "unchanged"


def summarize_directions(
    cells: tuple[CellWindow, ...], first: tuple[int, int], second: tuple[int, int]
) -> list[dict[str, Any]]:
    """Return area-weighted positive and negative magnitudes for each group."""
    rows = summarize_turnover(cells, first, second)
    lookup = {(c.grid_id, (c.younger_bp, c.older_bp)): c for c in cells}
    for row in rows:
        grids = row["grid_ids"]
        if not grids:
            row["groups"] = None
            continue
        weights = [cell_area_km2(lookup[g, first].latitude) for g in grids]
        if any(not math.isfinite(weight) or weight <= 0 for weight in weights):
            raise ValueError("Directional area weights must be finite and positive")
        exact_weights = [Fraction(w) for w in weights]
        vectors = [
            (
                classify_means(lookup[g, first].estimates),
                classify_means(lookup[g, second].estimates),
            )
            for g in grids
        ]
        groups = {}
        for group in GROUPS:
            changes = [
                Fraction(cast(float, after[group]))
                - Fraction(cast(float, before[group]))
                for before, after in vectors
            ]
            zero = Fraction(0)
            total = sum(exact_weights, zero)
            positive_exact = (
                sum(
                    (
                        w * max(d, zero)
                        for w, d in zip(exact_weights, changes, strict=True)
                    ),
                    zero,
                )
                / total
            )
            negative_exact = (
                sum(
                    (
                        w * max(-d, zero)
                        for w, d in zip(exact_weights, changes, strict=True)
                    ),
                    zero,
                )
                / total
            )

            def represented(value: Fraction) -> float:
                result = float(value)
                if value and result == 0:
                    raise ValueError("Directional change is not representable")
                return result

            area_prevalence = {}
            directions = [_direction(change) for change in changes]
            for label in ("increase", "decrease", "unchanged"):
                members = [
                    grid
                    for grid, direction in zip(grids, directions, strict=True)
                    if direction == label
                ]
                area = sum(
                    (
                        weight
                        for weight, direction in zip(
                            exact_weights, directions, strict=True
                        )
                        if direction == label
                    ),
                    zero,
                )
                fraction = area / total
                area_prevalence[label] = {
                    "grid_ids": members,
                    "fraction": represented(fraction),
                    "fraction_exact": str(fraction),
                }
            groups[group] = {
                "positive_pp": represented(positive_exact),
                "negative_pp": represented(negative_exact),
                "signed_pp": represented(positive_exact - negative_exact),
                "area_prevalence": area_prevalence,
            }
        row["groups"] = groups
    return rows


def directional_calculation_pins(root: Path) -> dict[str, str]:
    """Bind the executed directional and inherited calculation sources."""
    result = calculation_pins(root)
    name = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/directional_change.py"
    digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
        raise ValueError("runtime source differs from requested repository: " + name)
    result[name] = digest
    return result


def main() -> None:
    """Print seven transitions after reconciling and pinning public inputs."""
    import argparse

    from .inputs import SOURCE_PATHS, load_cells
    from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    root = parser.parse_args().repository.resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)

    def pins() -> dict[str, str]:
        return {
            str(p): hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths
        }

    source = pins()
    code = directional_calculation_pins(root)
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    transitions = [
        {
            "older_bp": WINDOWS[i + 1],
            "younger_bp": WINDOWS[i],
            "bands": summarize_directions(cells, WINDOWS[i + 1], WINDOWS[i]),
        }
        for i in range(7)
    ]
    if source != pins() or code != directional_calculation_pins(root):
        raise ValueError("Source bytes changed during execution")
    print(
        json.dumps(
            {
                "source": "10.1594/PANGAEA.937075",
                "source_sha256": source,
                "calculation_sha256": code,
                "transitions": transitions,
            },
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
