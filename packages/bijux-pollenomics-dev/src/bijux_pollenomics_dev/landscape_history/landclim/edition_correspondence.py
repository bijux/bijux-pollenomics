"""Compare LandClim I and II native open-category labels on shared cells."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from statistics import median
from typing import Any, cast

from bijux_pollenomics.collection.sources.boundaries.store import (
    load_repository_country_boundaries,
)
from bijux_pollenomics.collection.sources.landclim.time_windows import (
    landclim_i,
    landclim_i_cells,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.value_lineage import (
    WORKBOOK_PINS,
)
from bijux_pollenomics.config import NORDIC_BBOX

from .edition_group_audit import (
    ARCHIVE,
    CERTIFICATE_SHA256,
    GROUP_CERTIFICATE,
    GROUP_REPORT,
    REPORT_SHA256,
    evergreen_members,
    grouped_rows,
    monotone_calibration,
)
from .edition_taxon_audit import (
    SINGLETON_CANDIDATES,
    candidate_rows,
    validate_source_definitions,
)
from .inputs import SOURCE, SOURCE_PATHS, load_cells
from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells

WINDOWS = ("0-100 BP", "100-350 BP", "350-700 BP", "2700-3200 BP", "5700-6200 BP")
SOURCE_STATUSES = {"eligible", "invalid", "no_data"}


def _source_status(value: dict[str, Any] | None, unit: str) -> str:
    if value is None:
        return "missing"
    if not isinstance(value, dict):
        raise ValueError("LandClim source record must be an object")
    if value.get("unit") != unit:
        raise ValueError("LandClim source unit differs")
    status = value.get("status")
    if not isinstance(status, str) or status not in SOURCE_STATUSES:
        raise ValueError("Unknown LandClim source status")
    if status == "eligible":
        for field in ("mean", "se"):
            number = value.get(field)
            try:
                valid = (
                    not isinstance(number, bool)
                    and isinstance(number, (int, float))
                    and math.isfinite(number)
                    and number >= 0
                )
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError("LandClim source value is invalid")
        if value["mean"] > (1 if unit == "proportion_of_grid_cell" else 100):
            raise ValueError("LandClim source mean exceeds its unit")
    return status


def _edition_row(
    key: tuple[str, str], a: dict[str, Any] | None, b: dict[str, Any] | None
) -> dict[str, Any]:
    first = _source_status(a, "proportion_of_grid_cell")
    second = _source_status(b, "percentage_cover")
    status = (
        "missing_both_editions"
        if first == second == "missing"
        else "missing_landclim_i"
        if first == "missing"
        else "missing_landclim_ii"
        if second == "missing"
        else "both_editions_ineligible"
        if first != "eligible" and second != "eligible"
        else "landclim_i_" + first
        if first != "eligible"
        else "landclim_ii_" + second
        if second != "eligible"
        else "paired"
    )
    unavailable = [
        {
            "edition": edition,
            "status": state,
            "reason": None if value is None else value.get("reason"),
        }
        for edition, state, value in (
            ("landclim_i", first, a),
            ("landclim_ii", second, b),
        )
        if state != "eligible"
    ]
    return {
        "physical_cell": key[0],
        "window": key[1],
        "status": status,
        "landclim_i": a,
        "landclim_ii": b,
        "difference_pp": b["mean"] - 100 * a["mean"]
        if status == "paired" and a is not None and b is not None
        else None,
        **({"unavailable_editions": unavailable} if unavailable else {}),
    }


def join(
    first: dict[tuple[str, str], dict[str, Any]],
    second: dict[tuple[str, str], dict[str, Any]],
) -> list[dict[str, Any]]:
    """Join literal windows and physical cells while preserving missing members."""
    rows = []
    for key in sorted(first.keys() | second.keys()):
        rows.append(_edition_row(key, first.get(key), second.get(key)))
    return rows


def common_support(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize the same paired cells across all declared printed windows."""
    cells: dict[str, dict[str, dict[str, Any]]] = {}
    valid_statuses = {
        "paired",
        "missing_landclim_i",
        "missing_landclim_ii",
        "landclim_ii_invalid",
        "landclim_ii_no_data",
        "landclim_i_invalid",
        "landclim_i_no_data",
        "both_editions_ineligible",
        "missing_both_editions",
    }
    for row in rows:
        cell, window, status = row["physical_cell"], row["window"], row["status"]
        if not isinstance(cell, str) or not cell or window not in WINDOWS:
            raise ValueError("Invalid LandClim cell or printed window")
        if not isinstance(status, str) or status not in valid_statuses:
            raise ValueError("Unknown LandClim correspondence status")
        if window in cells.setdefault(cell, {}):
            raise ValueError("Duplicate LandClim cell/window")
        difference = row["difference_pp"]
        if status == "paired":
            try:
                finite = (
                    not isinstance(difference, bool)
                    and isinstance(difference, (int, float))
                    and math.isfinite(difference)
                )
            except OverflowError:
                finite = False
            if not finite:
                raise ValueError("Paired LandClim difference must be finite")
        elif difference is not None:
            raise ValueError("Unavailable LandClim difference must remain missing")
        if "landclim_i" not in row or "landclim_ii" not in row:
            raise ValueError("LandClim edition records are required for support")
        actual = _edition_row((cell, window), row["landclim_i"], row["landclim_ii"])
        if status != actual["status"] or difference != actual["difference_pp"]:
            raise ValueError("LandClim disposition differs from edition records")
        if row.get("unavailable_editions", []) != actual.get(
            "unavailable_editions", []
        ):
            raise ValueError("LandClim unavailable reasons differ from edition records")
        cells[cell][window] = row
    complete = []
    excluded = []
    for cell, windows in sorted(cells.items()):
        unavailable = [
            {
                "window": window,
                "status": windows[window]["status"]
                if window in windows
                else "missing_cell_window",
                **(
                    {"unavailable_editions": windows[window]["unavailable_editions"]}
                    if window in windows and "unavailable_editions" in windows[window]
                    else {}
                ),
            }
            for window in WINDOWS
            if window not in windows or windows[window]["status"] != "paired"
        ]
        if unavailable:
            excluded.append({"physical_cell": cell, "unavailable_windows": unavailable})
        else:
            complete.append(cell)
    summaries = []
    for window in WINDOWS:
        differences = [cells[cell][window]["difference_pp"] for cell in complete]
        summaries.append(
            {
                "window": window,
                "paired_count": len(differences),
                "median_difference_pp": median(differences) if differences else None,
                "minimum_difference_pp": min(differences) if differences else None,
                "maximum_difference_pp": max(differences) if differences else None,
            }
        )
    return {
        "union_cell_count": len(cells),
        "complete_cell_ids": complete,
        "excluded_cells": excluded,
        "paired_rows": len(complete) * len(WINDOWS),
        "windows": summaries,
        "scope": "The universe is the observed union of source cells, excluding cells absent from both editions. The same paired cells are retained across all five printed windows; existing LandClim II admission includes eligible high- and low-quality cells. These are descriptive source labels, not harmonized vegetation change or independent validation.",
    }


def quality_sensitivity(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare always-high cells with the existing complete paired cohort."""
    support = common_support(rows)
    by_cell = {(row["physical_cell"], row["window"]): row for row in rows}
    classifications = []
    always_high = []
    for cell in support["complete_cell_ids"]:
        labels = []
        for window in WINDOWS:
            record = by_cell[(cell, window)].get("landclim_ii")
            quality = record.get("quality") if isinstance(record, dict) else None
            labels.append(quality if isinstance(quality, str) else None)
        if any(label not in {"high", "low"} for label in labels):
            classification = "unknown"
        elif all(label == "high" for label in labels):
            classification = "always_high"
            always_high.append(cell)
        elif all(label == "low" for label in labels):
            classification = "always_low"
        else:
            classification = "mixed"
        classifications.append(
            {
                "physical_cell": cell,
                "classification": classification,
                "window_quality": [
                    {"window": window, "quality": label}
                    for window, label in zip(WINDOWS, labels, strict=True)
                ],
            }
        )
    high_set = set(always_high)
    high_support = common_support(
        [row for row in rows if row["physical_cell"] in high_set]
    )
    return {
        "complete_cell_ids": support["complete_cell_ids"],
        "excluded_common_support_cells": support["excluded_cells"],
        "cell_quality": classifications,
        "always_high_cell_ids": always_high,
        "all_complete_windows": support["windows"],
        "always_high_windows": high_support["windows"],
        "scope": "Quality and geographic support change together; these unharmonized source-label comparisons are descriptive, not causal, representative, significance tests or ecological trends.",
    }


def inspect(repository: Path) -> dict[str, Any]:
    """Rebuild source owners, check native values, then compare their selected rows."""
    repository = repository.resolve()
    raw = repository / "data/landclim/raw"
    paths = (
        set(SOURCE_PATHS)
        | {PREDECESSOR_RECEIPT, GROUP_REPORT, GROUP_CERTIFICATE}
        | {f"data/landclim/raw/{name}" for name in WORKBOOK_PINS}
    )

    def hashes() -> dict[str, str]:
        return {
            p: hashlib.sha256((repository / p).read_bytes()).hexdigest()
            for p in sorted(paths)
        }

    before = hashes()
    if (
        before[GROUP_REPORT] != REPORT_SHA256
        or before[GROUP_CERTIFICATE] != CERTIFICATE_SHA256
    ):
        raise ValueError("LandClim grouping certificate identity differs")
    grouping_bytes = (repository / GROUP_REPORT).read_bytes()
    if hashlib.sha256(grouping_bytes).hexdigest() != REPORT_SHA256:
        raise ValueError("LandClim grouping bytes differ from certificate identity")
    group_report = json.loads(grouping_bytes)
    evergreen_taxa = evergreen_members(group_report, before[ARCHIVE])
    validate_source_definitions(
        (raw / "landclim_ii_taxa_pft_ppe_fsp_values.csv").read_bytes()
    )
    if any(
        before[f"data/landclim/raw/{name}"] != digest
        for name, digest in WORKBOOK_PINS.items()
    ):
        raise ValueError("LandClim I workbook identity differs")
    boundaries = load_repository_country_boundaries(repository / "data")
    native: dict[tuple[str, str, str], dict[str, object]] = {}
    lineage: list[dict[str, object]] = []
    for filename, group in (
        ("landclim_i_land_cover_types.xlsx", "land_cover_types"),
        ("landclim_i_plant_functional_types.xlsx", "plant_functional_types"),
    ):
        landclim_i._merge_landclim_i_time_windows(
            native,
            raw / filename,
            value_group=group,
            bbox=NORDIC_BBOX,
            country_boundaries=boundaries,
            lineage=lineage,
        )
    locators = {
        (str(r["physical_cell"]), str(r["window"])): r
        for r in lineage
        if r["group"] == "land_cover_types"
    }
    if len(locators) != sum(r["group"] == "land_cover_types" for r in lineage):
        raise ValueError("Duplicate LandClim I source cell/window")
    features = json.loads((repository / SOURCE).read_text())["features"]
    first: dict[tuple[str, str], dict[str, Any]] = {}
    first_taxa: dict[tuple[str, str], dict[str, Any]] = {}
    first_group: dict[tuple[str, str], dict[str, Any]] = {}
    for feature in features:
        p = feature["properties"]
        if p.get("dataset_id") != "897303" or p.get("country") != "Sweden":
            continue
        cell = landclim_i_cells.physical_cell_key(feature["geometry"])
        key = (cell, p["time_label"])
        if key in first or key[1] not in WINDOWS:
            raise ValueError("Duplicate or unknown LandClim I cell/window")
        parent = native.get(("897303", *key))
        locator = locators.get(key)
        if parent is None or locator is None:
            raise ValueError("LandClim I native cell/window absent")
        owner = parent["properties"]
        assert isinstance(owner, dict)
        if (
            p["value_unit"] != "proportion_of_grid_cell"
            or p["reconstruction_values"] != owner["reconstruction_values"]
            or p["standard_errors"] != owner["standard_errors"]
            or p["country"] != owner["country"]
            or feature["geometry"] != parent["geometry"]
        ):
            raise ValueError(
                "LandClim I normalized source differs from native workbook"
            )
        first_taxa[key] = {
            "mean": {
                code: p["reconstruction_values"]["plant_functional_types"][code]
                for code, *_ in SINGLETON_CANDIDATES
            },
            "se": {
                code: p["standard_errors"]["plant_functional_types"][code]
                for code, *_ in SINGLETON_CANDIDATES
            },
        }
        first_group[key] = {
            "evergreen": p["reconstruction_values"]["land_cover_types"][
                "Evergreen Trees"
            ],
            "tse": p["reconstruction_values"]["plant_functional_types"]["TSE"],
            "evergreen_se": p["standard_errors"]["land_cover_types"]["Evergreen Trees"],
            "tse_se": p["standard_errors"]["plant_functional_types"]["TSE"],
        }
        first[key] = {
            "grid": locator["source_grid_id"],
            "mean": p["reconstruction_values"]["land_cover_types"]["Open Grass/Herb"],
            "se": p["standard_errors"]["land_cover_types"]["Open Grass/Herb"],
            "unit": p["value_unit"],
            "status": "eligible",
            "locator": locator,
        }
    selected_native = {
        (physical, window)
        for (dataset, physical, window), feature in native.items()
        if dataset == "897303"
        and cast(dict[str, Any], feature["properties"])["country"] == "Sweden"
    }
    if set(first) != selected_native:
        raise ValueError("LandClim I Swedish-centre inventory differs from source")
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    physical_keys = {}
    for feature in features:
        properties = feature["properties"]
        if (
            properties.get("dataset_id") != "937075"
            or properties.get("country") != "Sweden"
        ):
            continue
        source_key = (
            str(properties["parent_grid_record_id"]),
            properties["time_start_bp"],
            properties["time_end_bp"],
        )
        if source_key in physical_keys:
            raise ValueError("Duplicate LandClim II grid/window")
        physical_keys[source_key] = landclim_i_cells.physical_cell_key(
            feature["geometry"]
        )
    second: dict[tuple[str, str], dict[str, Any]] = {}
    second_taxa: dict[tuple[str, str], dict[str, Any]] = {}
    for c in cells:
        window = f"{c.younger_bp}-{c.older_bp} BP"
        if window not in WINDOWS:
            continue
        key = (physical_keys[(c.grid_id, c.younger_bp, c.older_bp)], window)
        if key in second:
            raise ValueError("Duplicate LandClim II physical cell/window")
        second_taxa[key] = {"mean": c.estimates, "se": c.standard_errors}
        second[key] = {
            "grid": c.grid_id,
            "mean": c.estimates["OL"] if math.isfinite(c.estimates["OL"]) else None,
            "se": c.standard_errors["OL"]
            if math.isfinite(c.standard_errors["OL"])
            else None,
            "unit": "percentage_cover",
            "status": c.status,
            "quality": c.quality,
            "reason": c.reason,
        }
    rows = join(first, second)
    if hashes() != before:
        raise ValueError("LandClim source identity changed during comparison")
    summary = []
    for window in WINDOWS:
        members = [r for r in rows if r["window"] == window]
        values = [r["difference_pp"] for r in members if r["difference_pp"] is not None]
        summary.append(
            {
                "window": window,
                "dispositions": dict(Counter(r["status"] for r in members)),
                "median_difference_pp": median(values) if values else None,
                "minimum_difference_pp": min(values) if values else None,
                "maximum_difference_pp": max(values) if values else None,
            }
        )
    support = common_support(rows)
    return {
        "schema": "landclim-native-label-correspondence.v1",
        "source_sha256": before,
        "rows": rows,
        "singleton_candidates": {
            "scope": "Native labels and source values retained separately; no cross-edition taxon or denominator mapping is admitted.",
            "first_edition_definition": "https://doi.org/10.1111/gcb.12737",
            "second_edition_parameter_source": "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv",
            "nominal_panel_sizes": {"landclim_i": 25, "landclim_ii": 31},
            "missing_evidence": "Authenticated per-cell/window pollen-type definitions, included taxa and denominator transformation for each edition, with an expert-reviewed mapping.",
            "rows": candidate_rows(rows, first_taxa, second_taxa),
        },
        "grouped_candidates": {
            "scope": "Release-specific evergreen values and a conditional Juniperus exclusion; cross-edition taxonomy and denominators remain unadmitted.",
            "grouping_evidence": GROUP_REPORT,
            "rows": grouped_rows(rows, first_group, second_taxa, evergreen_taxa),
        },
        "native_label_monotone_calibration": monotone_calibration(
            rows, support["complete_cell_ids"], "2700-3200 BP"
        ),
        "windows": summary,
        "common_support": support,
        "quality_sensitivity": quality_sensitivity(rows),
        "scope": "Swedish-centre modeled source labels on equal derived cells and printed windows; taxon membership, contributors, endpoint rules and cross-edition uncertainty are not harmonized. Neither source is an independent vegetation observation.",
    }


def main() -> None:
    """Print source-bound matched and unmatched cross-edition rows as JSON."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.repository), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
