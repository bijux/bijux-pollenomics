"""Decompose changing-support Swedish band means using matched cells."""

from __future__ import annotations

from fractions import Fraction
from math import fsum
from typing import Any, cast

from .aggregation import band_index, cell_area_km2
from .classification import METRIC_KEYS, classify_means
from .inputs import WINDOWS, CellWindow


def decompose(
    cells: tuple[CellWindow, ...], older: tuple[int, int], younger: tuple[int, int]
) -> list[dict[str, Any]]:
    """Compare available means through the pairwise eligible intersection."""
    if older not in WINDOWS or younger not in WINDOWS or older == younger:
        raise ValueError("Two distinct published windows are required")
    lookup = {(c.grid_id, (c.younger_bp, c.older_bp)): c for c in cells}
    if len(lookup) != len(cells):
        raise ValueError("Duplicate grid/window")
    centers: dict[str, tuple[float, float]] = {}
    for c in cells:
        center = (c.longitude, c.latitude)
        if c.grid_id in centers and centers[c.grid_id] != center:
            raise ValueError("Grid center changes between windows")
        centers[c.grid_id] = center
    rows = []
    for index in range(5):
        populations = []
        for window in (older, younger):
            populations.append(
                {
                    c.grid_id
                    for c in cells
                    if c.status == "eligible"
                    and (c.younger_bp, c.older_bp) == window
                    and band_index(c.latitude, 5) == index
                }
            )
        old_ids, new_ids = populations
        shared = old_ids & new_ids

        def population(ids: set[str]) -> dict[str, Any]:
            areas = {grid: cell_area_km2(centers[grid][1]) for grid in sorted(ids)}
            area = fsum(areas.values())
            return {
                "grid_ids": list(areas),
                "count": len(areas),
                "area_km2": area,
                "weights": {grid: value / area for grid, value in areas.items()},
            }

        def mean(
            ids: set[str], window: tuple[int, int], metric: str
        ) -> Fraction | None:
            if not ids:
                return None
            values = [
                (
                    Fraction(cell_area_km2(centers[grid][1])),
                    Fraction(
                        cast(
                            float,
                            classify_means(lookup[grid, window].estimates)[metric],
                        )
                    ),
                )
                for grid in sorted(ids)
            ]
            return sum((w * value for w, value in values), Fraction(0)) / sum(
                (w for w, _ in values), Fraction(0)
            )

        def represented(value: Fraction | None) -> float | None:
            if value is None:
                return None
            rounded = float(value)
            if value and rounded == 0:
                raise ValueError("Support decomposition value is not representable")
            return rounded

        metrics = {}
        for metric in METRIC_KEYS:
            if metric == "cereal_share_non_tree":
                continue
            a, b = mean(old_ids, older, metric), mean(new_ids, younger, metric)
            x, y = mean(shared, older, metric), mean(shared, younger, metric)
            metrics[metric] = {
                "older_mean": represented(a),
                "older_intersection_mean": represented(x),
                "younger_intersection_mean": represented(y),
                "younger_mean": represented(b),
                "difference_pp": represented(
                    b - a if a is not None and b is not None else None
                ),
                "older_support_pp": represented(
                    x - a if x is not None and a is not None else None
                ),
                "within_cell_pp": represented(
                    y - x if x is not None and y is not None else None
                ),
                "newer_support_pp": represented(
                    b - y if b is not None and y is not None else None
                ),
            }
        rows.append(
            {
                "south_latitude": 55 + 3 * index,
                "north_latitude": 58 + 3 * index,
                "older": population(old_ids),
                "intersection": population(shared),
                "younger": population(new_ids),
                "metrics": metrics,
                "reason": "" if shared else "empty_intersection",
            }
        )
    return rows


def main() -> None:
    """Reconcile the public archive and emit all adjacent band contrasts."""
    import argparse
    import hashlib
    import json
    from pathlib import Path

    from bijux_pollenomics.core.filesystem import read_regular_file

    from .inputs import SOURCE_PATHS, load_cells
    from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells
    from .support_geometry_certificate import certificate_pins, certified_support
    from .support_geometry_source import reconcile_published_geometry
    from .turnover import calculation_pins

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--csv", action="store_true", help="write the reader table")
    mode.add_argument(
        "--geometry-certificate", action="store_true", help="write spherical enclosures"
    )
    mode.add_argument(
        "--verify-geometry", type=Path, help="reconcile a saved geometry certificate"
    )
    parser.add_argument("--checker", type=Path)
    parser.add_argument("--checker-sha256")
    args = parser.parse_args()
    geometry = args.geometry_certificate or args.verify_geometry is not None
    if geometry and (args.checker is None or args.checker_sha256 is None):
        parser.error("geometry modes require an exact support-sign checker and SHA-256")
    if not geometry and (args.checker is not None or args.checker_sha256 is not None):
        parser.error("checker arguments apply only to geometry modes")
    root = args.repository.resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)
    own = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/support_decomposition.py"

    def pins() -> dict[str, str]:
        return {
            path: hashlib.sha256((root / path).read_bytes()).hexdigest()
            for path in paths
        }

    source = pins()
    code = calculation_pins(root)
    geometry_code = certificate_pins(root) if geometry else {}
    digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if hashlib.sha256((root / own).read_bytes()).hexdigest() != digest:
        raise ValueError("Runtime decomposition source differs from repository")
    cells = load_cells(root)
    if geometry:
        reconcile_published_geometry(root, cells)
    else:
        reconcile_published_cells(root, cells)
    transitions: list[dict[str, Any]] = [
        {
            "older_bp": WINDOWS[i + 1],
            "younger_bp": WINDOWS[i],
            "bands": decompose(cells, WINDOWS[i + 1], WINDOWS[i]),
        }
        for i in range(len(WINDOWS) - 1)
    ]
    certificate = (
        certified_support(
            cells, transitions, checker=args.checker, checker_sha256=args.checker_sha256
        )
        if geometry
        else None
    )
    if (
        source != pins()
        or code != calculation_pins(root)
        or (geometry and geometry_code != certificate_pins(root))
        or hashlib.sha256((root / own).read_bytes()).hexdigest() != digest
    ):
        raise ValueError("Source bytes changed during execution")
    if certificate is not None:
        document = (
            json.dumps(
                {
                    **certificate,
                    "source": "10.1594/PANGAEA.937075",
                    "source_sha256": source,
                    "calculation_sha256": {**code, **geometry_code, own: digest},
                },
                indent=2,
                allow_nan=False,
                sort_keys=True,
            )
            + "\n"
        )
        if args.verify_geometry is None:
            print(document, end="")
        elif (
            read_regular_file(args.verify_geometry, max_bytes=16 * 1024**2)
            != document.encode()
        ):
            raise ValueError(
                "Retained geometry certificate differs from the exact source replay"
            )
        else:
            print(hashlib.sha256(document.encode()).hexdigest())
        return
    if args.csv:
        import csv
        import sys

        fields = [
            "older_bp",
            "younger_bp",
            "south_latitude",
            "north_latitude",
            "metric",
        ]
        for pop in ("older", "intersection", "younger"):
            fields.extend(
                f"{pop}_{suffix}"
                for suffix in ("grid_ids", "count", "area_km2", "weights")
            )
        fields.extend(
            (
                "older_mean",
                "older_intersection_mean",
                "younger_intersection_mean",
                "younger_mean",
                "older_support_pp",
                "within_cell_pp",
                "newer_support_pp",
                "difference_pp",
                "reason",
            )
        )
        writer = csv.DictWriter(sys.stdout, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for transition in transitions:
            for row in transition["bands"]:
                for metric, values in row["metrics"].items():
                    record = {
                        "older_bp": "-".join(map(str, transition["older_bp"])),
                        "younger_bp": "-".join(map(str, transition["younger_bp"])),
                        "south_latitude": row["south_latitude"],
                        "north_latitude": row["north_latitude"],
                        "metric": metric,
                        "reason": row["reason"],
                        **values,
                    }
                    for pop in ("older", "intersection", "younger"):
                        for key, value in row[pop].items():
                            record[f"{pop}_{key}"] = (
                                json.dumps(value, sort_keys=True, separators=(",", ":"))
                                if isinstance(value, (list, dict))
                                else value
                            )
                    writer.writerow(record)
        return
    print(
        json.dumps(
            {
                "source": "10.1594/PANGAEA.937075",
                "source_sha256": source,
                "calculation_sha256": {**code, own: digest},
                "transitions": transitions,
            },
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
