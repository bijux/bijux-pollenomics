"""Reconcile modeled Nordic cereal rows and check oldest-window stability."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from io import BytesIO, StringIO
import json
from math import gcd, lcm
from pathlib import Path
import subprocess
import sys
from typing import Any, cast
from zipfile import ZipFile

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows_bytes
from bijux_pollenomics.reporting.context.polygons import build_external_polygon_layer
from bijux_pollenomics.reporting.modeled_context import build_modeled_context_manifest
from bijux_pollenomics.reporting.modeled_context.publication_projection import (
    project_modeled_context_layers,
)
from bijux_pollenomics_dev.source_completion import landclim_modeled_panels

SOURCE = "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
ARCHIVE = "data/landclim/raw/landclim_ii_reveals_results.zip"
QUALITY = "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx"
MAPPING = "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv"
PINS = {
    SOURCE: "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e",
    ARCHIVE: "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86",
    QUALITY: "6b805ee27f07d3d047bb785ae5315388b1d3a4b123d510a27f77a86915bc7488",
    MAPPING: "32eac151566b41c186745dd077fabcddde06f64f9a3a2056699e88dbabd76d4d",
}
EDGES = (0, 100, 350, *range(700, 11701, 500))
WINDOWS = tuple(f"{a}-{b}" for a, b in zip(EDGES[:-1], EDGES[1:], strict=True))
AXIS = ("Secale", "Cerealia.t", "AL")
QUALITY_NAMES = {"1": "high", "2": "low", "nodata": "no_pollen_data"}
TOLERANCE = Fraction(1, 10**10)


def _snapshot(root: Path) -> dict[str, bytes]:
    result = {name: (root / name).read_bytes() for name in PINS}
    if any(sha256(result[name]).hexdigest() != digest for name, digest in PINS.items()):
        raise ValueError("Cereal source identity changed")
    return result


def _quality(body: bytes) -> dict[tuple[int, int], str]:
    rows = read_xlsx_sheet_rows_bytes(body, "GC_quality_by_TW")
    if not rows or tuple(rows[0]) != ("LCGRID_ID", "lonDD", "latDD", *WINDOWS):
        raise ValueError("Quality source window axis changed")
    result: dict[tuple[int, int], str] = {}
    for row in rows[1:]:
        if len(row) != 28 or not row[0].isascii() or not row[0].isdigit():
            raise ValueError("Invalid quality source row")
        grid = int(row[0])
        for index, value in enumerate(row[3:], 1):
            key = (grid, index)
            if key in result or value not in QUALITY_NAMES:
                raise ValueError("Repeated quality source or unknown status")
            result[key] = QUALITY_NAMES[value]
    if len(result) != 414 * 25:
        raise ValueError("Quality source roster changed")
    return result


def _archive(
    body: bytes, grids: set[int]
) -> dict[tuple[int, int], tuple[list[Fraction], list[Fraction]]]:
    extracted: dict[tuple[int, int], list[list[Fraction]]] = {}
    with ZipFile(BytesIO(body)) as archive:
        for index in range(1, 26):
            for kind in ("means", "standarderrors"):
                name = (
                    f"LANDCLIMII.RV.{kind}.JUN2021/"
                    f"TW{index}.RV.{'estimates' if kind == 'means' else kind}.jun21.csv"
                )
                if archive.namelist().count(name) != 1:
                    raise ValueError("Archive member identity changed")
                rows = list(csv.reader(StringIO(archive.read(name).decode("utf-8"))))
                if not rows or len(rows[0]) != 50 or len(set(rows[0])) != 50:
                    raise ValueError("Archive label axis changed")
                positions = [rows[0].index(label) for label in AXIS]
                seen: set[int] = set()
                for row in rows[1:]:
                    if len(row) != 50 or not row[0].isascii() or not row[0].isdigit():
                        raise ValueError("Invalid archive source row")
                    grid = int(row[0])
                    if grid in seen:
                        raise ValueError("Duplicate archive grid")
                    seen.add(grid)
                    if grid in grids:
                        values = [Fraction(Decimal(value)) for value in row[3:]]
                        selected = [
                            Fraction(Decimal(row[position])) for position in positions
                        ]
                        extracted.setdefault((grid, index), []).append(
                            values + selected
                        )
                if len(seen) != 420 or not grids.issubset(seen):
                    raise ValueError("Archive grid roster changed")
    result: dict[tuple[int, int], tuple[list[Fraction], list[Fraction]]] = {}
    for key, paired in extracted.items():
        if len(paired) != 2:
            raise ValueError("Archive mean and uncertainty are not paired")
        result[key] = (paired[0], paired[1])
    if len(result) != len(grids) * 25:
        raise ValueError("Archive window roster changed")
    return result


def _encode(window: int, mean: list[Fraction], error: list[Fraction]) -> dict[str, int]:
    a, b, group = mean[-3:]
    se_a, se_b, se_group = error[-3:]
    values = (group, a, b, se_group, se_a, se_b)
    if any(value < 0 for value in values):
        raise ValueError("Negative selected modeled quantity")
    scale = lcm(*(value.denominator for value in values))
    integers = [int(value * scale) for value in values]
    common = gcd(*integers) or 1
    encoded = [value // common for value in integers]
    return dict(
        zip(("mean", "meanA", "meanB", "groupSe", "seA", "seB"), encoded, strict=True),
        window=window,
    )


def _runtime_sources(root: Path) -> dict[str, str]:
    functions = (
        (
            read_xlsx_sheet_rows_bytes,
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py",
        ),
        (
            build_external_polygon_layer,
            "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/context/polygons/external.py",
        ),
        (
            build_modeled_context_manifest,
            "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/manifest.py",
        ),
        (
            project_modeled_context_layers,
            "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/publication_projection.py",
        ),
        (
            landclim_modeled_panels.derive,
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/landclim_modeled_panels.py",
        ),
    )
    host = Path(__file__).resolve(strict=True)
    expected_host = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/landclim_cereal_screen/source.py"
    ).resolve()
    if not expected_host.is_relative_to(root) or host != expected_host:
        raise ValueError("Loaded source owner differs from the selected repository")
    paths = {host}
    for function, expected in functions:
        name = sys.modules[function.__module__].__file__
        if not name:
            raise ValueError("Source owner path is unavailable")
        path = Path(name).resolve(strict=True)
        expected_path = (root / expected).resolve()
        if not expected_path.is_relative_to(root) or path != expected_path:
            raise ValueError("Loaded source owner differs from the selected repository")
        paths.add(path)
    return {str(path): sha256(path.read_bytes()).hexdigest() for path in paths}


def inspect_source(repository: Path, checker: Path) -> dict[str, Any]:
    """Check source-bound modeled rows, under stated grouping and covariance premises."""
    root = repository.resolve(strict=True)
    executable = checker.resolve(strict=True)
    before = _snapshot(root)
    executable_hash = sha256(executable.read_bytes()).hexdigest()
    runtime = _runtime_sources(root)
    geojson = json.loads(before[SOURCE])
    layer = build_external_polygon_layer(geojson, source_path=root / SOURCE)
    manifest = build_modeled_context_manifest([layer])
    panel = landclim_modeled_panels.derive(geojson, manifest)
    projected = project_modeled_context_layers([layer])
    if len(panel) != 400:
        raise ValueError("Maintained modeled panel changed")
    exact = json.loads(before[SOURCE], parse_float=Decimal)
    features = [
        f["properties"]
        for f in exact["features"]
        if f["properties"].get("dataset_id") == "937075"
    ]
    grids: dict[int, str] = {}
    selected: dict[tuple[int, int], dict[str, Any]] = {}
    for feature in features:
        raw_grid, country = feature.get("parent_grid_record_id"), feature.get("country")
        if (
            not isinstance(raw_grid, str)
            or not raw_grid.isascii()
            or not raw_grid.isdigit()
            or not isinstance(country, str)
        ):
            raise ValueError("Invalid modeled cell identity")
        grid = int(raw_grid)
        label = feature.get("time_label")
        if (
            not isinstance(label, str)
            or not label.endswith(" BP")
            or label[:-3] not in WINDOWS
        ):
            raise ValueError("Invalid modeled window identity")
        index = WINDOWS.index(label[:-3]) + 1
        if (
            type(feature.get("time_start_bp")) is not int
            or type(feature.get("time_end_bp")) is not int
            or feature.get("time_start_bp") != EDGES[index - 1]
            or feature.get("time_end_bp") != EDGES[index]
            or feature.get("value_unit") != "percentage_cover"
        ):
            raise ValueError("Modeled time or unit identity changed")
        if grids.setdefault(grid, country) != country or (grid, index) in selected:
            raise ValueError("Repeated or conflicting modeled cell")
        selected[(grid, index)] = feature
    if len(grids) != 75 or len(selected) != 75 * 25:
        raise ValueError("Modeled cell roster changed")
    published: dict[tuple[int, int], dict[str, Any]] = {}
    projected_geojson = cast(dict[str, Any], projected[0]["geojson"])
    for feature in projected_geojson["features"]:
        properties = feature["properties"]
        if properties.get("dataset_id") != "937075":
            continue
        label = properties["time_label"]
        key = (int(properties["parent_grid_record_id"]), WINDOWS.index(label[:-3]) + 1)
        if key in published:
            raise ValueError("Duplicate projected cell")
        published[key] = properties
    if set(published) != set(selected):
        raise ValueError("Published projected cell roster changed")
    mapping = list(csv.DictReader(StringIO(before[MAPPING].decode("utf-8-sig"))))
    if (
        sum(
            row.get("PFT") == "AL"
            and row.get("PFT definition") == "Agricultural land - cereals"
            for row in mapping
        )
        != 1
    ):
        raise ValueError("Agricultural source group changed")
    quality = _quality(before[QUALITY])
    archive = _archive(before[ARCHIVE], set(grids))
    grid_rows: dict[int, list[dict[str, int]]] = {grid: [] for grid in grids}
    outcomes: Counter[str] = Counter()
    variance: Counter[str] = Counter()
    disagreement = 0
    for (grid, index), feature in selected.items():
        if feature.get("quality_class") != quality[(grid, index)]:
            raise ValueError("Published cell quality differs from source")
        mean, error = archive[(grid, index)]
        projected_row = published[(grid, index)]
        if (
            projected_row.get("country") != feature["country"]
            or projected_row.get("quality_class") != feature["quality_class"]
        ):
            raise ValueError("Published cell identity or quality changed")
        unavailable = feature["quality_class"] == "no_pollen_data" or not any(mean[:-3])
        for field in ("reconstruction_values", "standard_errors"):
            for label in AXIS:
                actual = projected_row[field][label]
                expected = None if unavailable else float(feature[field][label])
                if actual != expected:
                    raise ValueError(
                        "Published cell projection differs from represented input"
                    )
        for field, source in (
            ("reconstruction_values", mean),
            ("standard_errors", error),
        ):
            values = feature[field]
            if any(
                abs(Fraction(values[label]) - source[-3 + i]) >= TOLERANCE
                for i, label in enumerate(AXIS)
            ):
                raise ValueError("Published cereal cells differ from archive")
        if feature["quality_class"] == "no_pollen_data":
            outcomes["no_pollen_data"] += 1
            continue
        if not any(mean[:-3]):
            outcomes["empty"] += 1
            continue
        if any(value < 0 for value in mean[:-3] + error[:-3]):
            raise ValueError("Negative modeled source value")
        if abs(mean[-3] + mean[-2] - mean[-1]) >= TOLERANCE:
            raise ValueError("Declared cereal grouping differs from source")
        row = _encode(index, mean, error)
        group = row["groupSe"] < row["mean"]
        components = row["seA"] < row["meanA"] or row["seB"] < row["meanB"]
        disagreement += group != components
        mean_squared = (row["meanA"] + row["meanB"]) ** 2
        lower = (row["seA"] - row["seB"]) ** 2
        upper = (row["seA"] + row["seB"]) ** 2
        variance[
            "always"
            if mean_squared > upper
            else "never"
            if mean_squared <= lower
            else "variable"
        ] += 1
        grid_rows[grid].append(row)
        outcomes["admitted"] += 1
    request: dict[str, Any] = {"grids": []}
    for grid, rows in sorted(grid_rows.items()):
        if not rows:
            raise ValueError("No admitted windows for represented grid")
        rows.sort(key=lambda row: row["window"], reverse=True)
        oldest = next(
            (row["window"] for row in rows if row["groupSe"] < row["mean"]), 0
        )
        request["grids"].append({"owner": grid, "oldest": oldest, "rows": rows})
    request.update(
        always=variance["always"],
        never=variance["never"],
        uncertain=variance["variable"],
        groupingDifferences=disagreement,
        oldestHits=sum(grid["oldest"] != 0 for grid in request["grids"]),
    )
    response = subprocess.run(
        [str(executable)],
        input=json.dumps(request, separators=(",", ":")),
        text=True,
        capture_output=True,
        check=False,
    )
    if (
        response.returncode != 0
        or response.stdout.strip() != "cereal-oldest-screen-accepted"
    ):
        raise ValueError("Formal cereal screen refused represented inputs")
    if (
        _snapshot(root) != before
        or sha256(executable.read_bytes()).hexdigest() != executable_hash
        or _runtime_sources(root) != runtime
    ):
        raise ValueError("Cereal source or checker changed during analysis")
    return {
        "variance_mean": "sum_of_two_exact_native_component_means",
        "group_mean": "separately_reported_AL_mean_with_1e-10_reconciliation",
        "dataset": "937075",
        "source_sha256": dict(PINS),
        "checker_sha256": executable_hash,
        "source_owner_sha256": runtime[str(Path(__file__).resolve())],
        "variance_dispositions": dict(variance),
        "outcomes": dict(outcomes),
        "different_grouping_windows": disagreement,
        "oldest_hits": sum(grid["oldest"] != 0 for grid in request["grids"]),
        "oldest_no_hit": sum(grid["oldest"] == 0 for grid in request["grids"]),
        "grids": [
            {"owner": grid["owner"], "oldest": grid["oldest"]}
            for grid in request["grids"]
        ],
    }


def main() -> None:
    """Print the checked conditional source account without rewriting a report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            inspect_source(args.repository, args.checker), indent=2, sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
