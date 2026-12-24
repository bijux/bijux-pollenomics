"""Publish reproducible whole-cell modeled cohort comparisons."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from .represented_comparison import represented_comparison


def publish(repository: Path, destination: Path) -> None:
    """Write an accountable source receipt, summary table and descriptive figure."""
    repository = repository.resolve()
    destination = destination.resolve()
    if not destination.is_relative_to(repository):
        raise ValueError("Publication destination must be inside the repository")
    result = represented_comparison(repository)
    destination.mkdir(parents=True, exist_ok=False)
    try:
        _write_publication(destination, result)
    except BaseException:
        for name in (
            "receipt.json",
            "represented-change.csv",
            "cell-support.csv",
            "cohort-comparison.svg",
        ):
            (destination / name).unlink(missing_ok=True)
        destination.rmdir()
        raise


def _write_publication(destination: Path, result: dict[str, Any]) -> None:
    """Write only inside the exclusively created destination."""
    (destination / "receipt.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (destination / "cell-support.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        support_fields = (
            "grid_id",
            "younger_bp",
            "older_bp",
            "status",
            "reason",
            "source_OL",
            "source_AL",
        )
        writer = csv.DictWriter(stream, fieldnames=support_fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(result["support"])
    fields = (
        "cohort",
        "metric",
        "grid_ids",
        "count",
        "weight_denominator_km2",
        "cell_weights_km2",
        "older_weighted_numerator",
        "younger_weighted_numerator",
        "older_mean_percent",
        "younger_mean_percent",
        "change_percentage_points",
        "exclusion_status",
        "omitted_grid_ids",
        "omitted_weight_km2",
        "retained_weight_km2",
        "retained_change_percentage_points",
    )
    rows = []
    for cohort, data in result["cohorts"].items():
        for metric, value in data["metrics"].items():
            rows.append(
                {
                    "cohort": cohort,
                    "metric": metric,
                    "grid_ids": " ".join(data["grid_ids"]),
                    "count": len(data["grid_ids"]),
                    "weight_denominator_km2": str(
                        float(Fraction(data["weight_denominator"]))
                    ),
                    "cell_weights_km2": json.dumps(
                        {row["grid_id"]: row["weight_km2"] for row in data["members"]},
                        sort_keys=True,
                    ),
                    "older_weighted_numerator": value["older_numerator"],
                    "younger_weighted_numerator": value["younger_numerator"],
                    "older_mean_percent": value["older_mean"],
                    "younger_mean_percent": value["younger_mean"],
                    "change_percentage_points": value["change_pp"],
                    "exclusion_status": value["exclusion_status"],
                    "omitted_grid_ids": " ".join(value["omitted_grid_ids"]),
                    "omitted_weight_km2": value["omitted_weight_km2"],
                    "retained_weight_km2": value["retained_weight_km2"],
                    "retained_change_percentage_points": value["retained_change_pp"],
                }
            )
    with (destination / "represented-change.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 800 270",
            "role": "img",
            "aria-label": "Whole-cell modeled open land and agricultural cover change across three paired cohorts",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = "Matched represented whole-cell change (percentage points)"
    ET.SubElement(
        svg, "text", {"x": "20", "y": "24"}
    ).text = "Matched represented whole-cell change (percentage points)"
    ET.SubElement(
        svg, "text", {"x": "20", "y": "46"}
    ).text = "Younger 0–100 BP minus older 100–350 BP; not Swedish land-area coverage"
    ET.SubElement(
        svg,
        "line",
        {"x1": "650", "y1": "55", "x2": "650", "y2": "250", "stroke": "black"},
    )
    ET.SubElement(
        svg, "text", {"x": "650", "y": "265", "font-size": "12"}
    ).text = "0 pp"
    scale = 140 / max(
        1.0, *(abs(float(row["change_percentage_points"])) for row in rows)
    )
    for index, row in enumerate(rows):
        y = 78 + index * 30
        value = float(row["change_percentage_points"])
        width = abs(value) * scale
        ET.SubElement(
            svg,
            "rect",
            {
                "x": str(650 - width if value < 0 else 650),
                "y": str(y - 12),
                "width": str(width),
                "height": "12",
                "fill": "#315a7a",
            },
        )
        ET.SubElement(
            svg, "text", {"x": "20", "y": str(y), "font-size": "13"}
        ).text = f"{row['cohort']} · {row['metric']} (n={row['count']})"
        ET.SubElement(
            svg, "text", {"x": "385", "y": str(y), "font-size": "13"}
        ).text = f"{value:+.3f} pp"
    ET.ElementTree(svg).write(
        destination / "cohort-comparison.svg", encoding="unicode", xml_declaration=True
    )


def verify_publication(repository: Path, generated: Path) -> None:
    """Compare every governed output with a fresh generated copy."""
    retained = (
        repository / "reports/science/swedish-landscape-history/represented-cells"
    )
    for name in (
        "receipt.json",
        "represented-change.csv",
        "cell-support.csv",
        "cohort-comparison.svg",
    ):
        if (retained / name).read_bytes() != (generated / name).read_bytes():
            raise ValueError(f"Published output differs from generated output: {name}")


def main() -> None:
    """Accept an explicit repository and output directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.output)


if __name__ == "__main__":
    main()
