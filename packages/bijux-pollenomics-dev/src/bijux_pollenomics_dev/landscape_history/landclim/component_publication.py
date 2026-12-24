"""Publish the source-qualified Swedish modeled component comparison."""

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

from .component_source import source_components
from .inputs import SOURCE

FIELDS = (
    "comparison",
    "cohort",
    "south_latitude",
    "north_latitude",
    "omitted_grid_id",
    "status",
    "grid_ids",
    "weight_km2",
    "older_ol_percent",
    "younger_ol_percent",
    "older_al_percent",
    "younger_al_percent",
    "ol_change_pp",
    "al_change_pp",
    "noncereal_change_pp",
    "rye_change_pp",
    "other_cereal_change_pp",
    "heath_change_pp",
    "other_open_change_pp",
    "herb_change_pp",
    "cereal_closure_older_pp",
    "cereal_closure_younger_pp",
    "cereal_closure_change_pp",
    "open_closure_older_pp",
    "open_closure_younger_pp",
    "open_closure_change_pp",
    "closure_tolerance_pp",
    "composition_status",
    "level_term_pp",
    "mix_term_pp",
)


def verify_published(destination: Path) -> None:
    """Refuse a table or figure that differs from its publication receipt."""
    receipt = json.loads((destination / "receipt.json").read_bytes())
    for name, key in (
        ("component-change.csv", "table_sha256"),
        ("diverging-bars.svg", "figure_sha256"),
    ):
        path = destination / name
        if (
            path.is_symlink()
            or hashlib.sha256(path.read_bytes()).hexdigest() != receipt[key]
        ):
            raise ValueError(f"Publication file differs from its receipt: {name}")


def _source_revision(root: Path) -> str:
    """Require the recorded Git source blob to describe the working source bytes."""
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
    if actual != revision:
        raise ValueError("Working source bytes differ from the recorded Git blob")
    return revision


def publish(repository: Path, destination: Path) -> None:
    """Write an exclusively owned publication with a modeled-cover figure."""
    root = repository.resolve()
    target = destination.resolve()
    if not target.is_relative_to(root):
        raise ValueError("Publication destination must be inside the repository")
    revision = _source_revision(root)
    report = source_components(root)
    owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/component_publication.py"
    )
    if owner.is_symlink() or Path(__file__).resolve() != owner.resolve():
        raise ValueError("Publication owner differs from requested checkout")
    owner_hash = hashlib.sha256(owner.read_bytes()).hexdigest()
    target.mkdir(parents=True, exist_ok=False)
    try:
        rows: list[dict[str, Any]] = []
        for source in report["rows"]:
            rows.append({"comparison": "full", **source})
        for source in report["individual_cells"]:
            rows.append({"comparison": "cell", **source})
        for source in report["southern_fixed_recent_leave_one_out"]:
            rows.append(
                {
                    "comparison": "leave_one_out",
                    "cohort": "fixed_recent",
                    "south_latitude": 55,
                    "north_latitude": 58,
                    **source,
                }
            )
        csv_path = target / "component-change.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        key: " ".join(row[key])
                        if key == "grid_ids" and key in row
                        else row.get(key)
                        for key in FIELDS
                    }
                )
        figure = target / "diverging-bars.svg"
        plotting_version = _plot(root, figure, report["rows"])
        tree = ET.parse(figure)
        svg = tree.getroot()
        svg.set("role", "img")
        svg.set("aria-labelledby", "component-title component-description")
        namespace = "{http://www.w3.org/2000/svg}"
        for element in svg.iter():
            for child in list(element):
                if child.tag == f"{namespace}script":
                    element.remove(child)
        definitions = ET.SubElement(svg, f"{namespace}defs")
        pattern = ET.SubElement(
            definitions,
            f"{namespace}pattern",
            {
                "id": "component-hatch",
                "patternUnits": "userSpaceOnUse",
                "width": "8",
                "height": "8",
            },
        )
        ET.SubElement(
            pattern,
            f"{namespace}rect",
            {"width": "8", "height": "8", "fill": "#e2a434"},
        )
        ET.SubElement(
            pattern,
            f"{namespace}path",
            {
                "d": "M-2,2 L2,-2 M0,8 L8,0 M6,10 L10,6",
                "stroke": "#202020",
                "stroke-width": "1",
            },
        )
        for group in svg.iter(f"{namespace}g"):
            if "serie-1" in group.get("class", "").split():
                for bar in group.iter(f"{namespace}rect"):
                    if "rect" in bar.get("class", "").split():
                        bar.set("style", "fill:url(#component-hatch);stroke:#8e4d00")
            if group.get("id") == "activate-serie-1":
                for swatch in group.iter(f"{namespace}rect"):
                    swatch.set("style", "fill:url(#component-hatch);stroke:#8e4d00")
        title = ET.Element(
            "{http://www.w3.org/2000/svg}title", {"id": "component-title"}
        )
        title.text = "Recent modeled cereal and non-cereal open-land changes"
        desc = ET.Element(
            "{http://www.w3.org/2000/svg}desc", {"id": "component-description"}
        )
        missing_bands = [
            f"{row['south_latitude']} to {row['north_latitude']} degrees north"
            for row in report["rows"]
            if row["cohort"] == "fixed_recent" and row["status"] == "unavailable"
        ]
        missing_text = ", ".join(missing_bands) if missing_bands else "none"
        desc.text = f"Percentage-point changes in matched grid cells by latitude band. Unavailable bands: {missing_text}. See the linked table for exact values."
        svg.insert(0, desc)
        svg.insert(0, title)
        tree.write(figure, encoding="utf-8", xml_declaration=True)
        if hashlib.sha256(owner.read_bytes()).hexdigest() != owner_hash:
            raise ValueError("Publication owner changed during calculation")
        if _source_revision(root) != revision:
            raise ValueError("Source revision changed during publication")
        report["source_revision"] = {
            "kind": "git_blob",
            "path": SOURCE,
            "object_id": revision,
        }
        report["publication_sha256"] = owner_hash
        report["plotting_library"] = {"name": "pygal", "version": plotting_version}
        report["table_sha256"] = hashlib.sha256(csv_path.read_bytes()).hexdigest()
        report["figure_sha256"] = hashlib.sha256(figure.read_bytes()).hexdigest()
        (target / "receipt.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        verify_published(target)
    except BaseException:
        for name in ("component-change.csv", "diverging-bars.svg", "receipt.json"):
            (target / name).unlink(missing_ok=True)
        target.rmdir()
        raise


def _plot(_root: Path, figure: Path, rows: list[dict[str, Any]]) -> str:
    """Render a labelled comparison using the optional plotting extra."""
    try:
        pygal = importlib.import_module("pygal")
        style = importlib.import_module("pygal.style")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "Install the locked development dependencies to render the figure"
        ) from exc
    fixed = sorted(
        (row for row in rows if row["cohort"] == "fixed_recent"),
        key=lambda row: row["south_latitude"],
    )
    if len(fixed) != 5 or len({row["south_latitude"] for row in fixed}) != 5:
        raise ValueError("The fixed cohort must include five distinct latitude bands")
    if any(row["status"] not in {"available", "unavailable"} for row in fixed):
        raise ValueError("Unknown component support status")
    chart = pygal.Bar(
        title="Recent modeled cover change (percentage points)",
        style=style.Style(colors=("#315f80", "#a65d00")),
        width=1000,
        height=550,
        explicit_size=True,
        js=[],
        show_values=True,
        print_values_position="top",
        legend_at_bottom=True,
        truncate_legend=40,
        x_title="0–100 BP minus 100–350 BP",
    )
    chart.uuid = "landclim-components"
    chart.x_labels = [
        f"{row['south_latitude']}–{row['north_latitude']}°N"
        + (" (unavailable)" if row["status"] == "unavailable" else "")
        for row in fixed
    ]
    chart.add("Cereals (AL)", [row.get("al_change_pp") for row in fixed])
    chart.add(
        "Other open land (OL − AL)",
        [row.get("noncereal_change_pp") for row in fixed],
    )
    chart.render_to_file(str(figure))
    return str(pygal.__version__)


def main() -> None:
    """Parse publication paths and run the source-bound comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.destination)


if __name__ == "__main__":
    main()
