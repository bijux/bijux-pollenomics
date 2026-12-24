"""Publish source-qualified modeled-window contrasts and a direction matrix."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
from typing import Any
import xml.etree.ElementTree as ET

from .contrast_source import source_contrasts
from .inputs import SOURCE, WINDOWS

FIELDS = (
    "row_type",
    "grid_id",
    "latitude_degrees",
    "fixed_recent",
    "metric",
    "support",
    "comparison",
    "younger_start_bp",
    "younger_end_bp",
    "older_start_bp",
    "older_end_bp",
    "younger_duration_years",
    "older_duration_years",
    "younger_status",
    "older_status",
    "direction",
    "change_pp",
    "rate_pp_per_year",
    "rate_status",
    "requested_count",
    "eligible_count",
    "unavailable_count",
    "increase_count",
    "decrease_count",
    "tie_count",
    "grid_ids",
    "count",
    "weight_km2",
    "latest_direction",
    "earlier_same_direction",
    "earlier_observed",
    "earlier_unavailable",
    "earlier_tied",
    "timing_status",
    "contrast_span_younger_bp",
    "contrast_span_older_bp",
    "lower_bp",
    "before",
    "at",
    "status",
    "reason",
)


def _source_blob(root: Path) -> str:
    revision = subprocess.run(
        ["git", "-C", str(root), "rev-parse", f"HEAD:{SOURCE}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    actual = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "hash-object",
            "--no-filters",
            "--",
            str(root / SOURCE),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if revision != actual:
        raise ValueError("Working source bytes differ from the recorded Git blob")
    return revision


def verify_published(destination: Path) -> None:
    """Refuse a table or figure that differs from its receipt."""
    receipt = json.loads((destination / "receipt.json").read_bytes())
    for name, key in (
        ("contrast-calendar.csv", "table_sha256"),
        ("transition-matrix.svg", "figure_sha256"),
    ):
        path = destination / name
        if (
            path.is_symlink()
            or hashlib.sha256(path.read_bytes()).hexdigest() != receipt[key]
        ):
            raise ValueError(f"Publication file differs from receipt: {name}")


def _figure(destination: Path, report: dict[str, Any]) -> str:
    try:
        pygal = importlib.import_module("pygal")
        style = importlib.import_module("pygal.style")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "Install the locked development dependencies to render the figure"
        ) from exc
    transitions = [
        row
        for row in report["transitions"]
        if row["younger_start_bp"] in {window[0] for window in WINDOWS[:7]}
    ]
    grids = sorted({row["grid_id"] for row in transitions}, key=int)
    axis = [(grid, metric) for grid in grids for metric in ("source_OL", "source_AL")]
    positions = {key: index for index, key in enumerate(axis)}
    series: dict[str, list[tuple[int, int]]] = {
        key: [] for key in ("increase", "decrease", "tie", "unavailable")
    }
    for row in transitions:
        transition = WINDOWS.index((row["younger_start_bp"], row["younger_end_bp"])) + 1
        series[row["direction"]].append(
            (transition, positions[row["grid_id"], row["metric"]])
        )
    if sum(map(len, series.values())) != len(axis) * 7:
        raise ValueError("Recent transition matrix is incomplete")
    chart = pygal.XY(
        stroke=False,
        js=[],
        width=1100,
        height=1900,
        explicit_size=True,
        dots_size=5,
        legend_at_bottom=True,
        truncate_legend=30,
        style=style.Style(colors=("#22618a", "#b85c00", "#4e4e4e", "#858585")),
        title="Modeled mean changes across recent source windows",
        x_title="Transition number: 1 is the youngest; see table for bounds",
        y_title="Grid and modeled metric",
        x_labels=list(range(1, 8)),
        y_labels=list(range(len(axis))),
        x_value_formatter=lambda value: f"T{int(value)}",
        value_formatter=lambda value: (
            f"{axis[int(value)][0]} {'OL' if axis[int(value)][1] == 'source_OL' else 'AL'}"
            if value == int(value) and 0 <= value < len(axis)
            else str(value)
        ),
    )
    chart.uuid = "landclim-contrast-matrix"
    labels = {
        "increase": "Increase (circle)",
        "decrease": "Decrease (square)",
        "tie": "Tie (diamond)",
        "unavailable": "Unavailable (cross)",
    }
    for label, points in series.items():
        chart.add(labels[label], points)
    chart.render_to_file(str(destination))
    tree = ET.parse(destination)
    svg = tree.getroot()
    ns = "{http://www.w3.org/2000/svg}"
    for element in svg.iter():
        for child in list(element):
            if child.tag == f"{ns}script":
                element.remove(child)
    svg.set("role", "img")
    svg.set("aria-labelledby", "contrast-title contrast-description")
    title = ET.Element(f"{ns}title", {"id": "contrast-title"})
    title.text = "Recent modeled open-land and cereal mean changes by source grid"
    description = ET.Element(f"{ns}desc", {"id": "contrast-description"})
    description.text = "Seven native-window transitions for each grid and metric. Circle indicates increase, square decrease, diamond tie, and cross unavailable. The companion table contains exact source windows and values. Directions are conditional on modeled means and do not resolve temporal uncertainty."
    svg.insert(0, description)
    svg.insert(0, title)
    for group in svg.iter(f"{ns}g"):
        classes = group.get("class", "").split()
        index = next(
            (number for number in range(1, 4) if f"serie-{number}" in classes), None
        )
        if index is None:
            continue
        for parent in group.iter():
            for child in list(parent):
                if (
                    child.tag != f"{ns}circle"
                    or "dot" not in child.get("class", "").split()
                ):
                    continue
                x, y, radius = (float(child.get(key, "0")) for key in ("cx", "cy", "r"))
                common = {"class": child.get("class", "dot"), "stroke-width": "1.5"}
                if index == 1:
                    replacement = ET.Element(
                        f"{ns}rect",
                        {
                            **common,
                            "x": str(x - radius),
                            "y": str(y - radius),
                            "width": str(2 * radius),
                            "height": str(2 * radius),
                        },
                    )
                elif index == 2:
                    replacement = ET.Element(
                        f"{ns}polygon",
                        {
                            **common,
                            "points": f"{x},{y - radius} {x + radius},{y} {x},{y + radius} {x - radius},{y}",
                        },
                    )
                else:
                    replacement = ET.Element(
                        f"{ns}path",
                        {
                            **common,
                            "d": f"M{x - radius},{y - radius} L{x + radius},{y + radius} M{x - radius},{y + radius} L{x + radius},{y - radius}",
                            "fill": "none",
                            "stroke": "#4e4e4e",
                        },
                    )
                parent.remove(child)
                parent.append(replacement)
    tree.write(destination, encoding="utf-8", xml_declaration=True)
    return str(pygal.__version__)


def publish(repository: Path, destination: Path) -> None:
    """Generate a bounded source table, figure and reproducibility receipt."""
    root, target = repository.resolve(), destination.resolve()
    if not target.is_relative_to(root):
        raise ValueError("Publication destination must be inside the repository")
    source_blob = _source_blob(root)
    owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/contrast_publication.py"
    )
    if owner.is_symlink() or Path(__file__).resolve() != owner.resolve():
        raise ValueError("Publication owner differs from requested checkout")
    owner_hash = hashlib.sha256(owner.read_bytes()).hexdigest()
    report = source_contrasts(root)
    target.mkdir(parents=True, exist_ok=False)
    try:
        rows: list[dict[str, Any]] = []
        for key, label in (
            ("transitions", "adjacent"),
            ("longer_contrasts", "longer"),
            ("support_summaries", "support_summary"),
            ("turning_patterns", "turning"),
            ("common_support_comparisons", "common_support"),
        ):
            rows.extend({"row_type": label, **row} for row in report[key])
        rows.extend(
            {"row_type": "point_membership_event", **row}
            for row in report["bounded_point_screen"]["endpoint_events"]
        )
        rows.extend(
            {"row_type": key, **report[key]}
            for key in ("terminal_calendar", "raw_0_100")
        )
        table = target / "contrast-calendar.csv"
        with table.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        key: " ".join(row[key])
                        if key in {"grid_ids", "before", "at"} and key in row
                        else row.get(key)
                        for key in FIELDS
                    }
                )
        figure = target / "transition-matrix.svg"
        plotting_version = _figure(figure, report)
        if (
            _source_blob(root) != source_blob
            or hashlib.sha256(owner.read_bytes()).hexdigest() != owner_hash
        ):
            raise ValueError("Source or publication owner changed during generation")
        report.update(
            {
                "source_revision": {
                    "kind": "git_blob",
                    "path": SOURCE,
                    "object_id": source_blob,
                },
                "publication_sha256": owner_hash,
                "plotting_library": {"name": "pygal", "version": plotting_version},
                "table_sha256": hashlib.sha256(table.read_bytes()).hexdigest(),
                "figure_sha256": hashlib.sha256(figure.read_bytes()).hexdigest(),
            }
        )
        (target / "receipt.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        verify_published(target)
    except BaseException:
        for name in ("contrast-calendar.csv", "transition-matrix.svg", "receipt.json"):
            (target / name).unlink(missing_ok=True)
        target.rmdir()
        raise


def main() -> None:
    """Parse the repository and new publication destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.destination)


if __name__ == "__main__":
    main()
