"""Reconcile published pollen windows with source-label availability."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import hashlib
from io import StringIO
import json
from pathlib import Path
from typing import Any

from .. import land_use_lineage as lineage
from .. import land_use_lineage_account
from . import temporal

OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/temporal_inventory.py"
)
TEMPORAL_OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/temporal.py"
)
HISTORIES = Path("reports/science/swedish-landscape-history/cell-histories")
HISTORY_RECEIPT = HISTORIES / "receipt.json"
NATIVE_RECEIPT = Path(
    "reports/science/swedish-landscape-history/kk10-native/native-receipt.json"
)
HYDE_ACCOUNT = Path("reports/science/hyde-cropland-source-account.md")
NATIVE_WINDOWS = NATIVE_RECEIPT.parent
PINS = {
    HISTORY_RECEIPT: "3d99b28f5f42a22596185c1d071ce0b0795f2d37a491d2932407299174462434",
    NATIVE_RECEIPT: "19d9e885233422b7908f8ccbeab73775f5ccdb69badad9fd8491098c24185b68",
    HYDE_ACCOUNT: "ef480abd4bc8440770bbc1f265d12e18a658c4084f89db0ee28005a39806e637",
}
WINDOWS = ((0, 100), (100, 350), (350, 700)) + tuple(
    (start, start + 500) for start in range(700, 11700, 500)
)


def _read(root: Path, relative: Path) -> bytes:
    target = root / relative
    if (
        target.is_symlink()
        or not target.is_file()
        or not target.resolve().is_relative_to(root)
    ):
        raise ValueError(f"Required source is unavailable: {relative}")
    return target.read_bytes()


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _number(value: object) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("Boolean is not a source value")
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError("A source value is not finite")
    return number


def _check_row(row: dict[str, str], expected: dict[str, Any], grid: str) -> None:
    """Verify the exported status, support and modeled values against the receipt."""
    for key in (
        "grid_id",
        "status",
        "reason",
        "quality",
        "unit",
        "mean_source_locator",
    ):
        if row.get(key) != str(expected[key]):
            raise ValueError(f"History {grid} differs in {key}")
    for key in (
        "younger_bp",
        "older_bp",
        "latitude",
        "longitude",
        "source_OL",
        "source_AL",
    ):
        if _number(row.get(key)) != _number(expected[key]):
            raise ValueError(f"History {grid} differs in {key}")
    if row["unit"] != "percentage_cover":
        raise ValueError("Modeled pollen-reconstruction units are not percentage cover")
    if row["status"] == "eligible":
        if _number(row["source_OL"]) is None or _number(row["source_AL"]) is None:
            raise ValueError("Eligible pollen estimate is missing")
    elif (
        row["status"] not in {"no_data", "invalid"}
        or row["source_OL"]
        or row["source_AL"]
    ):
        raise ValueError("Unavailable pollen estimates must stay blank")


def _histories(
    root: Path, receipt: dict[str, Any], hashes: dict[str, str]
) -> list[dict[str, str]]:
    histories = receipt.get("histories")
    if not isinstance(histories, dict) or len(histories) != 26:
        raise ValueError("Published grid frame differs from the frozen 26-grid receipt")
    rows: list[dict[str, str]] = []
    for grid in sorted(histories, key=int):
        relative = HISTORIES / "cells" / grid / "history.csv"
        source = _read(root, relative)
        hashes[str(relative)] = _hash(source)
        values = list(csv.DictReader(StringIO(source.decode("utf-8"))))
        expected = histories[grid]
        if len(values) != 25 or len(expected) != 25:
            raise ValueError("Every grid requires its 25 published windows")
        if [(int(row["younger_bp"]), int(row["older_bp"])) for row in values] != list(
            WINDOWS
        ):
            raise ValueError("Published windows are missing, repeated or reordered")
        for row, authority in zip(values, expected, strict=True):
            _check_row(row, authority, grid)
            if row["grid_id"] != grid:
                raise ValueError("Grid ownership differs from the receipt")
            rows.append(row)
    return rows


def build(root: Path, *, independent_validation: bool = False) -> dict[str, Any]:
    """Keep all published grid-window keys and explicit temporal refusals."""
    root = root.resolve()
    if (
        Path(__file__).resolve() != (root / OWNER).resolve()
        or Path(temporal.__file__).resolve() != (root / TEMPORAL_OWNER).resolve()
    ):
        raise ValueError("Calculation owners differ from the selected checkout")
    hashes = {
        str(path): _hash(_read(root, path)) for path in (*PINS, OWNER, TEMPORAL_OWNER)
    }
    if any(hashes[str(path)] != pin for path, pin in PINS.items()):
        raise ValueError("Published source identity differs from its frozen receipt")
    ancestry = land_use_lineage_account.review(root)
    source_graph = tuple(
        lineage.Source(
            node["id"],
            node["kind"],
            tuple(node["documented_parents"]),
            node["ancestry_complete"],
        )
        for node in ancestry["nodes"]
    )
    decisions = {
        right: lineage.assess_lineage(
            source_graph, "landclim_937075", right, reference_reviewed=False
        )
        for right in ("local_native_kk10", "hyde_retained")
    }
    for decision in decisions.values():
        lineage.require_claim(decision, independent_validation=independent_validation)
    if independent_validation:
        raise ValueError(
            "Independent validation also requires matched physical and temporal support"
        )
    receipt = json.loads(_read(root, HISTORY_RECEIPT), parse_float=Decimal)
    native = json.loads(_read(root, NATIVE_RECEIPT))
    if (
        native["source"]["sha256"]
        != "88f1fc02479286df18cc5eb9273bcd335120ebe4714a8f6ce77aa22665ee6bef"
    ):
        raise ValueError("Native KK10 source identity differs")
    axes = native["axes"]
    if (axes["annual_bp_last"], axes["annual_bp_first"], axes["years"]) != (
        100,
        8000,
        7901,
    ):
        raise ValueError("Native annual label support differs")
    point_examples = []
    for name, lower, upper, packed_sum in (
        ("window-100-350.json", 100, 350, 280381),
        ("window-350-700.json", 350, 700, 375579),
    ):
        relative = NATIVE_WINDOWS / name
        data = _read(root, relative)
        hashes[str(relative)] = _hash(data)
        example = json.loads(data)
        expected = packed_sum / (upper - lower) * native["packing"]["scale_float32"]
        if (
            example["source_sha256"] != native["source"]["sha256"]
            or example["window_bp_half_open"] != [lower, upper]
            or example["native_index"] != [1836, 2376]
            or example["annual_points"] != upper - lower
            or example["packed_sum"] != packed_sum
            or abs(example["mean_fraction"] - expected) > 1e-14
        ):
            raise ValueError("Native point-label example differs from its receipt")
        point_examples.append(example)
    histories = _histories(root, receipt, hashes)
    records = []
    for row in histories:
        lower, upper = int(row["younger_bp"]), int(row["older_bp"])
        coverage = temporal.annual_label_coverage(lower, upper, 100, 8000)
        if coverage.status == "no_labels":
            kk10_reason = "unavailable: no native integer labels in this window"
        elif coverage.status == "partial_labels":
            kk10_reason = (
                "unavailable: native integer labels cover only part of this window"
            )
        else:
            kk10_reason = "unavailable: interval meaning and spatial aggregation are not qualified"
        records.append(
            {
                "grid_id": row["grid_id"],
                "latitude": row["latitude"],
                "longitude": row["longitude"],
                "younger_bp": lower,
                "older_bp": upper,
                "pollen_status": row["status"],
                "pollen_reason": row["reason"],
                "modeled_OL_percent": row["source_OL"],
                "modeled_AL_percent": row["source_AL"],
                "requested_integer_labels": coverage.requested,
                "native_integer_labels": coverage.available,
                "missing_integer_labels": coverage.requested - coverage.available,
                "native_label_status": coverage.status,
                "kk10_window_mean": kk10_reason,
                "hyde_window_mean": "unavailable: release, calendar correspondence and reuse remain unqualified",
                "kk10_ancestry": decisions["local_native_kk10"].decision,
                "hyde_ancestry": decisions["hyde_retained"].decision,
            }
        )
    if len(records) != 650:
        raise ValueError("Published frame must preserve all 650 grid-window keys")
    for source_path, digest in hashes.items():
        if _hash(_read(root, Path(source_path))) != digest:
            raise ValueError("A source or calculation owner changed during inventory")
    return {
        "schema_version": "swedish-land-use-temporal-eligibility.v1",
        "source_sha256": hashes,
        "limits": [
            "KK10 integer labels are not established annual interval means or matched spatial support.",
            "HYDE calendar, exact release and reuse decisions remain unresolved; no values are copied.",
            "Published pollen reconstructions are modeled source windows, not raw lake observations.",
        ],
        "native_point_examples": point_examples,
        "lineage_source_sha256": ancestry["source_sha256"],
        "validation_design": {
            "requested_grid_windows": len(records),
            "verified_untouched_validation_rows": 0,
            "reason": "No preregistered untouched comparison or matched model support is established for this published frame; actual prior exposure is not inferred.",
        },
        "rows": records,
    }


def main() -> None:
    """Print the source-bound inventory for a selected checkout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--independent-validation", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.repository, independent_validation=args.independent_validation),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
