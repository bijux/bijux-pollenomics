"""Hypothetical SE-envelope sensitivity for retained Swedish modeled cells.

Run with ``python -m bijux_pollenomics_dev.essd_reproduction.pft_covariance.rounding_sensitivity``.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from typing import Any
import zipfile

from bijux_pollenomics.collection.sources.landclim.collection.receipt import (
    predecessor as receipt,
)
from bijux_pollenomics.core.filesystem import regular_inputs as bounded_inputs
from bijux_pollenomics_dev.essd_reproduction import pft_crosswalk as source
from bijux_pollenomics_dev.landscape_history.landclim import (
    paired_sensitivity as paired,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS, load_cells

from . import archive

PREDECESSOR_RECEIPT = "data/landclim/provenance/landclim-raw-predecessor.json"
REPORT = "reports/science/publication-correspondence/pft-crosswalk/joint-covariance/report.json"
REFUSALS = "reports/science/publication-correspondence/pft-crosswalk/joint-covariance/refusals.csv"
PINS = {
    **paired.PINS,
    **{str(path): digest for path, digest in source.PINNED.items()},
    str(
        source.SOURCE_RECEIPT
    ): "c2a34ecfc5fc83a811b9a7d84eb3ff4d44edce403f1c06d3de9cc43048ddf80e",
    REPORT: "692d3f384df5835f1836c5491291a971f1171b9bc68575acbb77f6ba38b5d3fe",
    REFUSALS: "c5bccd0e2fe939cb8300e52a1ea405fa7230f267d07b5d8254c2d38bc4b6f742",
}
PREDECESSOR_SHA256 = "eb4350724c176d0dbcb7e441f2d21489bdae1cfff7ebe3088eab27093f315677"
THRESHOLDS = tuple(map(Fraction, ("0", "0.0005", "0.005", "0.05", "0.5")))


def minimum_uniform_half_width(values: tuple[Fraction, ...]) -> Fraction:
    """Return the smallest uniform ±epsilon that can satisfy the triangle.

    The result is only a necessary-condition sensitivity under a hypothetical
    common absolute envelope; it neither infers rounding nor recovers covariance.
    """
    if len(values) != 3 or any(not isinstance(v, Fraction) or v < 0 for v in values):
        raise ValueError("Three nonnegative exact standard errors required")
    return max(Fraction(0), (2 * max(values) - sum(values)) / 3)


def _pins(repository: Path) -> dict[str, str]:
    return {
        name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
        for name in PINS
    }


def _calculation_pins(*, use_receipt_views: bool) -> dict[str, str]:
    pins = paired._calculation_pins()
    own = sys.modules[__name__]
    for name, module in (
        ("pft_crosswalk", source),
        ("pft_covariance.archive", archive),
        ("rounding_sensitivity", own),
    ):
        if module.__file__ is None:
            raise ValueError("Calculation source path unavailable")
        pins[name] = hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
    if use_receipt_views:
        if receipt.__file__ is None:
            raise ValueError("Receipt source path unavailable")
        pins["landclim_receipt_predecessor"] = hashlib.sha256(
            Path(receipt.__file__).read_bytes()
        ).hexdigest()
        if bounded_inputs.__file__ is None:
            raise ValueError("Bounded input source path unavailable")
        pins["bounded_regular_inputs"] = hashlib.sha256(
            Path(bounded_inputs.__file__).read_bytes()
        ).hexdigest()
    return pins


def _threshold_counts(rows: list[dict[str, Any]], epsilon: Fraction) -> dict[str, int]:
    """Count exact boundary equality as not excluded by this necessary test."""
    excluded = sum(Fraction(row["minimum_epsilon_pp"]) > epsilon for row in rows)
    return {"still_excluded": excluded, "not_excluded": len(rows) - excluded}


def diagnostic(repository: Path, *, use_receipt_views: bool = False) -> dict[str, Any]:
    """Read pinned native SEs and reconcile them to existing Swedish refusals."""
    if type(use_receipt_views) is not bool:
        raise ValueError("Receipt view selection must be boolean")
    repository = repository.resolve()
    if _pins(repository) != PINS:
        raise ValueError("Retained input identity changed")
    calculation_pins = _calculation_pins(use_receipt_views=use_receipt_views)
    views = None
    if use_receipt_views:
        # Only the explicit shared-view route requires historical custody.
        views = receipt.capture_receipt_views(
            repository / "data/landclim/raw", repository / PREDECESSOR_RECEIPT
        )
        if views.successor.receipt_sha256 != PINS[str(source.SOURCE_RECEIPT)]:
            raise ValueError("Current archive receipt changed")
    receipt_record = json.loads((repository / source.SOURCE_RECEIPT).read_bytes())
    datasets = [d for d in receipt_record["datasets"] if d["dataset_id"] == "937075"]
    assets = [
        a for a in receipt_record["assets"] if a["filename"] == source.ARCHIVE.name
    ]
    if (
        len(datasets) != 1
        or datasets[0]["doi"] != "https://doi.org/10.1594/PANGAEA.937075"
        or source.ARCHIVE.name not in datasets[0]["files"]
        or len(assets) != 1
        or assets[0]["dataset_id"] != "937075"
        or assets[0]["sha256"] != PINS[str(source.ARCHIVE)]
    ):
        raise ValueError("Current archive receipt changed")
    mapping_bytes = (
        views.successor.asset(source.MAPPING.name)
        if views is not None
        else (repository / source.MAPPING).read_bytes()
    )
    source._source_mapping(mapping_bytes)
    cells = load_cells(repository)
    with (repository / paired.DISPOSITIONS).open(
        newline="", encoding="utf-8"
    ) as stream:
        dispositions = list(csv.DictReader(stream))
    paired._reconcile(cells, dispositions)
    report = json.loads((repository / REPORT).read_bytes())
    if report.get("schema_version") != "landclim-partial-joint-covariance.v1":
        raise ValueError("Retained covariance report schema changed")
    windows = {window: index + 1 for index, window in enumerate(WINDOWS)}
    eligible = {
        (cell.grid_id, windows[cell.younger_bp, cell.older_bp]): cell
        for cell in cells
        if cell.status == "eligible"
    }
    unknown = [
        {
            "grid_id": c.grid_id,
            "window": windows[c.younger_bp, c.older_bp],
            "status": c.status,
            "reason": c.reason,
        }
        for c in cells
        if c.status != "eligible"
    ]
    if len(eligible) + len(unknown) != len(cells):
        raise ValueError("Swedish grid/window denominator changed")
    assessed: list[dict[str, Any]] = []
    expected_deficits: dict[tuple[str, int], Fraction] = {}
    literals: dict[tuple[str, int], tuple[str, ...]] = {}
    archive_input = (
        BytesIO(views.successor.asset(source.ARCHIVE.name))
        if views is not None
        else repository / source.ARCHIVE
    )
    with zipfile.ZipFile(archive_input) as data:
        members = source._members(data)
        header: list[str] | None = None
        for window in range(1, 26):
            header, means = source._records(data, members["mean"][window], header)
            _, errors = source._records(data, members["se"][window], header)
            by_mean = {row["LCGRID_ID"]: row for row in means}
            by_error = {row["LCGRID_ID"]: row for row in errors}
            if set(by_mean) != set(by_error):
                raise ValueError("Native mean/SE cell identities changed")
            for grid, position in sorted(key for key in eligible if key[1] == window):
                cell = eligible[grid, position]
                mean, error = by_mean[grid], by_error[grid]
                if any(
                    float(archive._number(row[key])) != value
                    for row in (mean, error)
                    for key, value in (
                        ("lonDD", cell.longitude),
                        ("latDD", cell.latitude),
                    )
                ):
                    raise ValueError("Native cell coordinates changed")
                if any(
                    float(archive._number(mean[name])) != cell.estimates[name]
                    or float(archive._number(error[name])) != cell.standard_errors[name]
                    for name in ("ET", "ST", "OL")
                ):
                    raise ValueError("Native or normalized component values changed")
                if (
                    abs(
                        sum(
                            (
                                archive._number(mean[name])
                                for name in ("ET", "ST", "OL")
                            ),
                            Fraction(),
                        )
                        - 100
                    )
                    > archive.MEAN_THRESHOLD
                ):
                    raise ValueError("Conditional percentage total not supported")
                text = tuple(error[name] for name in ("ET", "ST", "OL"))
                values = tuple(archive._number(value) for value in text)
                epsilon = minimum_uniform_half_width(values)
                key = (grid, window)
                literals[key] = text
                if epsilon:
                    expected_deficits[key] = 3 * epsilon
                assessed.append(
                    {
                        "grid_id": grid,
                        "window": window,
                        "standard_error_literals_pp": dict(
                            zip(("ET", "ST", "OL"), text, strict=True)
                        ),
                        "minimum_epsilon_pp": str(epsilon),
                    }
                )
    if len(assessed) != len(eligible):
        raise ValueError("Native eligible rows incomplete")
    actual_deficits: dict[tuple[str, int], Fraction] = {}
    with (repository / REFUSALS).open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["constraint"] != "declared_constant_total":
                continue
            key = (row["LCGRID_ID"], int(row["window"]))
            if key not in eligible:
                continue
            if (
                key in actual_deficits
                or row["margin_side"] != "lower"
                or row["disposition"] != "conditional_point_covariance_infeasible"
            ):
                raise ValueError("Retained constant-total refusal changed")
            native = json.loads(row["child_se_literals"])
            if tuple(native[name] for name in ("ET", "ST", "OL")) != literals[key]:
                raise ValueError("Retained refusal literals changed")
            actual_deficits[key] = Fraction(row["violation_magnitude_exact"])
    if actual_deficits != expected_deficits:
        raise ValueError("Native triangle deficits disagree with retained refusals")
    counts = Counter(c.status for c in cells)
    failures = len(expected_deficits)
    thresholds = [
        {"epsilon_pp": str(epsilon), **_threshold_counts(assessed, epsilon)}
        for epsilon in THRESHOLDS
    ]
    if (
        _pins(repository) != PINS
        or _calculation_pins(use_receipt_views=use_receipt_views) != calculation_pins
    ):
        raise ValueError("Input or calculation identity changed during analysis")
    if (
        views is not None
        and hashlib.sha256(
            bounded_inputs.read_regular_file(
                repository / PREDECESSOR_RECEIPT, max_bytes=65536
            )
        ).hexdigest()
        != PREDECESSOR_SHA256
    ):
        raise ValueError("Historical receipt changed during analysis")
    input_pins = {
        **PINS,
        **({PREDECESSOR_RECEIPT: PREDECESSOR_SHA256} if views is not None else {}),
    }
    return {
        "schema_version": "swedish-landclim-se-envelope-sensitivity.v1",
        "scope": "Hypothetical uniform absolute ±epsilon on each recorded ET/ST/OL standard error, in percentage points, under a conditional constant total. This necessary triangle condition does not establish full covariance feasibility or infer provider rounding.",
        "source_attribution": "Fyfe et al. (2021), PANGAEA 937075, https://doi.org/10.1594/PANGAEA.937075, CC BY 4.0. Historical modeled estimates; no historical model rerun or field validation.",
        "identity_scope": (
            "The successor receipt and its eight assets are captured and checked together; the archive and mapping are read from that capture. Other inputs and direct calculation modules are checked before and after, without authenticating the loaded runtime. The historical producer pins an older receipt and was not replayed."
            if views is not None
            else "Input and calculation hashes are checked before and after; they do not bind each read to one open file or authenticate the loaded runtime. The historical producer pins an older receipt and was not replayed; this consumer independently checks the current receipt and archive."
        ),
        "population": {
            "total": len(cells),
            "assessed": len(assessed),
            "not_assessed": len(unknown),
            "no_data": counts["no_data"],
            "invalid": counts["invalid"],
        },
        "point_triangle_failures": failures,
        "point_triangle_not_excluded": len(assessed) - failures,
        "thresholds": thresholds,
        "assessed_rows": assessed,
        "unassessed_rows": unknown,
        "input_sha256": input_pins,
        "calculation_sha256": calculation_pins,
    }


def main() -> None:
    """Print the source-pinned sensitivity as JSON without creating a file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument(
        "--use-receipt-views",
        action="store_true",
        help="also authenticate the retained historical receipt and use the shared successor capture",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            diagnostic(args.repository, use_receipt_views=args.use_receipt_views),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
