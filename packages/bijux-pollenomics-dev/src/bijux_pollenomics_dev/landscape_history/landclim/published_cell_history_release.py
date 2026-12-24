"""Render source-qualified histories for published Swedish-centred cells."""

from __future__ import annotations

import argparse
from contextlib import suppress
import csv
import json
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from .published_cell_histories import histories

FIELDS = (
    "grid_id",
    "longitude",
    "latitude",
    "younger_bp",
    "older_bp",
    "status",
    "reason",
    "quality",
    "source_OL",
    "source_AL",
    "source_Secale",
    "source_Cerealia_t",
    "unit",
    "normalized_source",
    "raw_archive_source",
    "mean_source_locator",
    "standard_error_source_locator",
    "quality_source",
    "recent_OL_change_pp",
    "recent_AL_change_pp",
)


def _figure(grid: str, rows: list[dict[str, Any]]) -> ET.ElementTree:
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 820 310",
            "role": "img",
            "aria-label": f"Grid {grid}: modeled open land (solid line and circles) and agricultural cover (dashed line and squares) by BP window; missing windows are gaps",
        },
    )
    ET.SubElement(svg, "title").text = f"Grid {grid}: published modeled cover"
    ET.SubElement(
        svg, "text", {"x": "20", "y": "24"}
    ).text = f"Grid {grid}: modeled OL (solid, circles) and AL (dashed, squares)"
    ET.SubElement(
        svg, "text", {"x": "20", "y": "45", "font-size": "12"}
    ).text = "Percentage cover; horizontal axis BP1950, window midpoints; gaps indicate no valid estimate"
    ET.SubElement(
        svg,
        "line",
        {"x1": "60", "y1": "255", "x2": "775", "y2": "255", "stroke": "black"},
    )
    ET.SubElement(
        svg,
        "line",
        {"x1": "60", "y1": "55", "x2": "60", "y2": "255", "stroke": "black"},
    )
    values = [
        float(row[metric])
        for row in rows
        for metric in ("source_OL", "source_AL")
        if row[metric] is not None
    ]
    low, high = min([0.0, *values]), max([100.0, *values])
    for value in (low, (low + high) / 2, high):
        y = 255 - 200 * (value - low) / (high - low)
        ET.SubElement(
            svg, "text", {"x": "18", "y": str(y + 4), "font-size": "11"}
        ).text = str(value)
    for value in (0, 6000, 11700):
        x = 60 + 715 * value / 11700
        ET.SubElement(
            svg, "text", {"x": str(x), "y": "275", "font-size": "11"}
        ).text = str(value)
    for metric, color in (("source_OL", "#315a7a"), ("source_AL", "#b45309")):
        line_style = {"stroke-dasharray": "6 4"} if metric == "source_AL" else {}
        run: list[str] = []
        for row in rows:
            value = row[metric]
            if value is None:
                if run:
                    ET.SubElement(
                        svg,
                        "polyline",
                        {
                            "points": " ".join(run),
                            "fill": "none",
                            "stroke": color,
                            "stroke-width": "2",
                            **line_style,
                        },
                    )
                    run = []
                continue
            x = 60 + 715 * ((row["younger_bp"] + row["older_bp"]) / 2) / 11700
            y = 255 - 200 * (float(value) - low) / (high - low)
            point = f"{x:.3f},{y:.3f}"
            run.append(point)
            if metric == "source_OL":
                ET.SubElement(
                    svg,
                    "circle",
                    {"cx": f"{x:.3f}", "cy": f"{y:.3f}", "r": "2", "fill": color},
                )
            else:
                ET.SubElement(
                    svg,
                    "rect",
                    {
                        "x": f"{x - 2:.3f}",
                        "y": f"{y - 2:.3f}",
                        "width": "4",
                        "height": "4",
                        "fill": color,
                    },
                )
        if run:
            ET.SubElement(
                svg,
                "polyline",
                {
                    "points": " ".join(run),
                    "fill": "none",
                    "stroke": color,
                    "stroke-width": "2",
                    **line_style,
                },
            )
    return ET.ElementTree(svg)


def publish(repository: Path, destination: Path) -> None:
    """Publish each grid once in a fresh repository-contained output directory."""
    root, destination = repository.resolve(), destination.resolve()
    if not destination.is_relative_to(root):
        raise ValueError("Output must be inside the requested repository")
    receipt = histories(root)
    if any(
        not grid.isascii() or not grid.isdigit() or str(int(grid)) != grid
        for grid in receipt["histories"]
    ):
        raise ValueError("Grid identifier is not a canonical decimal")
    destination.mkdir(parents=True, exist_ok=False)
    try:
        _write_release(destination, receipt)
    except BaseException:
        for grid in receipt["histories"]:
            directory = destination / "cells" / grid
            if directory.is_dir():
                for name in ("history.csv", "history.svg"):
                    (directory / name).unlink(missing_ok=True)
                with suppress(OSError):
                    directory.rmdir()
        (destination / "receipt.json").unlink(missing_ok=True)
        for directory in (destination / "cells", destination):
            with suppress(OSError):
                directory.rmdir()
        raise


def _write_release(destination: Path, receipt: dict[str, Any]) -> None:
    """Write only to the exclusively created release directory."""
    (destination / "receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    for grid, rows in receipt["histories"].items():
        directory = destination / "cells" / grid
        directory.mkdir(parents=True)
        with (directory / "history.csv").open(
            "w", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            change = receipt["recent_change_pp"][grid]
            writer.writerows(
                {
                    **row,
                    "recent_OL_change_pp": change["source_OL"],
                    "recent_AL_change_pp": change["source_AL"],
                }
                for row in rows
            )
        _figure(grid, rows).write(
            directory / "history.svg", encoding="unicode", xml_declaration=True
        )


def verify_release(repository: Path, generated: Path) -> None:
    """Compare every retained release artifact to a fresh generated copy."""
    retained = repository / "reports/science/swedish-landscape-history/cell-histories"
    source_files = {
        p.relative_to(retained)
        for p in retained.rglob("*")
        if p.is_file() and p.name != "README.md"
    }
    generated_files = {
        p.relative_to(generated) for p in generated.rglob("*") if p.is_file()
    }
    if source_files != generated_files:
        raise ValueError("Generated history inventory differs from retained release")
    for relative in source_files:
        original, fresh = retained / relative, generated / relative
        if (
            original.is_symlink()
            or fresh.is_symlink()
            or original.read_bytes() != fresh.read_bytes()
        ):
            raise ValueError(
                f"Retained history differs from generated output: {relative}"
            )


def main() -> None:
    """Accept the pinned repository and fresh output location."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.output)


if __name__ == "__main__":
    main()
