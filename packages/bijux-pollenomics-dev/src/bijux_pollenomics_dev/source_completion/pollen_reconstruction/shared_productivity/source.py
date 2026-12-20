"""Bind the shared-productivity certificate to retained Swedish panel inputs."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
from typing import Any
import zipfile

from .certificate import Bracket, Comparison, certify

ROOT = "docs/report/pollen-reconstruction"
ARCHIVE = "data/landclim/raw/landclim_ii_reveals_results.zip"
PANELS = {
    "Poaceae": "swedish-observed-common-panel",
    "Ulmus": "swedish-observed-lake-panels",
}
PINS = {
    ARCHIVE: "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86",
    f"{ROOT}/swedish-observed-common-panel/report.json": "009e9d5613fa4adec6b887e5c20c7a78d406bbe2ac93deef2e73b48618ee2330",
    f"{ROOT}/swedish-observed-common-panel/window-domain.json": "151f4ea8604f81bac9a5e056294f6b6e567e5e6e005ab1ffdf95e333b3c7bc1a",
    f"{ROOT}/swedish-observed-common-panel/published-model-comparison.json": "7cfede17b61e33067c156927bb425c75eb733c5f203f63aa6bf9cf38db06f9fd",
    f"{ROOT}/swedish-observed-lake-panels/report.json": "a68d112c80202cb2b97245434a2cfe01af8f8f71733141f54768c711388ff7c2",
    f"{ROOT}/swedish-observed-lake-panels/window-domain.json": "3e156285d7b75a387c520506a49ce6d5846abf9d0b146a4c9a6c382e5cd38000",
    f"{ROOT}/swedish-observed-lake-panels/published-model-comparison.json": "9fd22af053f8bca83ca4a39e435a8603f303a6b0372301c42d6348e921137aed",
}
GRIDS = ("779", "830", "880")


def _pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate source JSON key")
        result[key] = value
    return result


def _read(repository: Path) -> dict[str, bytes]:
    result = {}
    for name, digest in PINS.items():
        path = repository / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Required retained source is unavailable")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Retained source identity differs")
        result[name] = raw
    return result


def _json(raw: bytes) -> dict[str, Any]:
    value = json.loads(
        raw,
        object_pairs_hook=_pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(
            ValueError("Nonfinite source value")
        ),
    )
    if not isinstance(value, dict):
        raise ValueError("Retained source object differs")
    return value


def _archive(raw: bytes) -> dict[tuple[str, int], dict[str, Fraction]]:
    rows: dict[tuple[str, int], dict[str, Fraction]] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for index in range(25):
            name = f"LANDCLIMII.RV.means.JUN2021/TW{index + 1}.RV.estimates.jun21.csv"
            if archive.namelist().count(name) != 1:
                raise ValueError("Archive window identity differs")
            reader = csv.DictReader(io.StringIO(archive.read(name).decode("utf-8")))
            if reader.fieldnames is None or len(reader.fieldnames) != len(
                set(reader.fieldnames)
            ):
                raise ValueError("Archive column identity differs")
            for row in reader:
                grid = row["LCGRID_ID"]
                if grid not in GRIDS:
                    continue
                key = grid, index
                if key in rows:
                    raise ValueError("Archive grid/window identity repeats")
                try:
                    values = {
                        taxon: Fraction(row[taxon])
                        for taxon in ("Betula", "Poaceae", "Ulmus")
                    }
                except (KeyError, ValueError, ZeroDivisionError) as error:
                    raise ValueError("Archive taxon value differs") from error
                if any(value < 0 for value in values.values()):
                    raise ValueError("Archive taxon value is negative")
                rows[key] = values
    if set(rows) != {(grid, index) for grid in GRIDS for index in range(25)}:
        raise ValueError("Archive grid/window population differs")
    return rows


def _panel(
    snapshots: dict[str, bytes],
    other: str,
    archive: dict[tuple[str, int], dict[str, Fraction]],
) -> tuple[Comparison, ...]:
    folder = PANELS[other]
    report = _json(snapshots[f"{ROOT}/{folder}/report.json"])
    domain = _json(snapshots[f"{ROOT}/{folder}/window-domain.json"])
    reference = _json(snapshots[f"{ROOT}/{folder}/published-model-comparison.json"])
    assumptions = report["scientific_assumptions"]
    if assumptions.get("pooling_panel", assumptions.get("literal_panel")) != [
        "Betula",
        other,
    ] or not assumptions["count_weighting"].startswith(
        "Maintained fixed-site method sums count/(site-specific deposition*shared PPE)"
    ):
        raise ValueError("Retained panel or producer model differs")
    edges = assumptions["age_window_edges_cal_bp"]
    if (
        type(edges) is not list
        or len(edges) != 26
        or any(type(x) is not int for x in edges)
        or any(a >= b for a, b in zip(edges, edges[1:], strict=False))
    ):
        raise ValueError("Retained age-window edges differ")
    expected = set(archive)
    statuses: dict[tuple[str, int], str] = {}
    for item in domain["windows"]:
        key = item["grid_id"], item["window_index"]
        if key not in expected or key in statuses or type(key[1]) is not int:
            raise ValueError("Window disposition identity differs")
        status = item["classification"]
        missing = item["missing_native_dataset_ids"]
        if (
            status
            not in ("complete_membership", "partial_membership", "all_members_absent")
            or type(missing) is not list
            or item["missing_units_filled_as_zero"] is not False
            or (status == "complete_membership") != (len(missing) == 0)
        ):
            raise ValueError("Window disposition semantics differ")
        statuses[key] = status
    if set(statuses) != expected:
        raise ValueError("Window disposition population differs")
    counts = {
        status: list(statuses.values()).count(status)
        for status in (
            "complete_membership",
            "partial_membership",
            "all_members_absent",
        )
    }
    if (
        domain["declared_grid_windows"] != 75
        or domain["classification_counts"] != counts
    ):
        raise ValueError("Window disposition counts differ")
    complete = {
        key for key, status in statuses.items() if status == "complete_membership"
    }
    refused = {
        (item["grid_id"], item["TW_index"] - 1)
        for item in reference["source_cohort_refusals"]
    }
    if (
        len(complete) != 45
        or len(refused) != 30
        or complete & refused
        or complete | refused != expected
        or len(reference["source_cohort_refusals"]) != 30
    ):
        raise ValueError("Complete and refused cohort identity differs")
    rows: dict[tuple[str, int], Comparison] = {}
    for item in report["multisite_baseline_windows"]:
        key = item["grid_id"], item["window_index"]
        if key not in complete or key in rows or type(key[1]) is not int:
            raise ValueError("Retained prediction identity differs")
        index = key[1]
        if [item["younger_cal_bp"], item["older_cal_bp_exclusive"]] != edges[
            index : index + 2
        ]:
            raise ValueError("Retained prediction window support differs")
        cover = item["conditional_panel_cover"]
        if (
            type(cover) is not list
            or len(cover) != 2
            or any(
                type(x) not in (float, int) or not math.isfinite(x) or not 0 <= x <= 1
                for x in cover
            )
            or abs(sum(cover) - 1) > 1e-12
        ):
            raise ValueError("Retained binary cover is invalid")
        represented_cover = Fraction(cover[0])
        native = archive[key]
        total = native["Betula"] + native[other]
        if total <= 0:
            raise ValueError("Archive binary panel has zero mass")
        rows[key] = Comparison(
            f"{key[0]}:TW{index + 1}", represented_cover, native["Betula"] / total
        )
    if set(rows) != complete:
        raise ValueError("Retained prediction population differs")
    for summary in reference["baseline_model_comparator_summary"]:
        grid = summary["grid_id"]
        if grid not in GRIDS:
            raise ValueError("Comparator grid identity differs")
        values = [
            abs(row.cover - row.archive) for key, row in rows.items() if key[0] == grid
        ]
        if len(values) != summary["baseline_compared_windows"]:
            raise ValueError("Comparator window count differs")
        for field, number in (
            ("median", statistics.median(values)),
            ("maximum", max(values)),
        ):
            if abs(
                number - Fraction(summary[f"{field}_absolute_model_ratio_difference"])
            ) > Fraction(1, 10**14):
                raise ValueError("Retained comparator summary differs")
    if len(reference["baseline_model_comparator_summary"]) != len(GRIDS) or {
        row["grid_id"] for row in reference["baseline_model_comparator_summary"]
    } != set(GRIDS):
        raise ValueError("Comparator grid roster differs")
    return tuple(rows[key] for key in sorted(rows))


def inspect_source(repository: Path, checker: Path) -> dict[str, dict[str, Bracket]]:
    """Reconcile both retained panels and certify the same shared multiplier."""
    repository = repository.resolve(strict=True)
    snapshots = _read(repository)
    archive = _archive(snapshots[ARCHIVE])
    result: dict[str, dict[str, Bracket]] = {}
    for other in PANELS:
        rows = _panel(snapshots, other, archive)
        result[other] = {"all": certify(rows, checker)}
        for grid in GRIDS:
            selected = tuple(row for row in rows if row.identity.startswith(f"{grid}:"))
            result[other][grid] = certify(selected, checker)
    if _read(repository) != snapshots:
        raise ValueError("Retained source changed during certification")
    return result
