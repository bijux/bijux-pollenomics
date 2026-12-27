"""Render the bounded synthetic pooling comparison without field claims."""

from __future__ import annotations

import csv
from io import StringIO
import json
from typing import Any, cast
from xml.etree import ElementTree as ET

from .synthetic import compare_synthetic


def synthetic_products() -> dict[str, bytes]:
    """Return a table, figure and complete source-raw synthetic input record."""
    runs = {
        name: compare_synthetic(changing=changed)
        for name, changed in (("constant", False), ("changing", True))
    }
    if any(
        runs["constant"][key] != runs["changing"][key]
        for key in (
            "example_resource_sha256",
            "love_configuration",
            "taxa",
            "example_rings",
        )
    ):
        raise ValueError("Synthetic scenarios use different model inputs")
    buffer = StringIO(newline="")
    columns = ["scenario", "ring_mean_m", "component", "pooled", "duration_weighted"]
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    table: list[dict[str, Any]] = []
    for name, result in runs.items():
        for row in result["rows"]:
            for label, suffix in (
                ("synthetic_open", "synthetic_open"),
                ("cereal", "cereal"),
            ):
                table.append(
                    {
                        "scenario": name,
                        "ring_mean_m": row["ring_mean_m"],
                        "component": label,
                        "pooled": row[f"pooled_{suffix}"],
                        "duration_weighted": row[f"averaged_{suffix}"],
                    }
                )
    writer.writerows(table)
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 1100 420",
            "role": "img",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = "Synthetic LOVE: pooled counts and duration-weighted inversions"
    ET.SubElement(
        svg, "desc"
    ).text = "Invented counts and example parameters; markers preserve signed source-raw values. Synthetic open equals assumed non-Secale Gras plus Secale and is not Swedish OL."
    values = [
        float(row[key]) for row in table for key in ("pooled", "duration_weighted")
    ]
    lower, upper = min(values + [0.0]), max(values + [0.0])
    span = upper - lower or 1.0

    def x(value: float) -> str:
        return str(300 + 700 * (value - lower) / span)

    for index, row in enumerate(table):
        y = 64 + 39 * index
        ET.SubElement(
            svg, "text", {"x": "10", "y": str(y), "font-size": "15"}
        ).text = f"{row['scenario']} {row['ring_mean_m']} m {row['component']}"
        ET.SubElement(
            svg,
            "line",
            {
                "x1": x(float(row["pooled"])),
                "x2": x(float(row["duration_weighted"])),
                "y1": str(y - 5),
                "y2": str(y - 5),
                "stroke": "#444",
            },
        )
        for key, color in (("pooled", "#174a78"), ("duration_weighted", "#ba4b12")):
            ET.SubElement(
                svg,
                "circle",
                {"cx": x(float(row[key])), "cy": str(y - 5), "r": "5", "fill": color},
            )
    ET.SubElement(
        svg, "text", {"x": "10", "y": "405", "font-size": "14"}
    ).text = f"Source-raw fraction; axis {lower:.5g}–{upper:.5g}. Blue: pooled counts; orange: duration weighted. Synthetic only."
    return {
        "synthetic-inputs.json": (
            json.dumps(runs, sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode(),
        "synthetic-comparison.csv": buffer.getvalue().encode(),
        "synthetic-comparison.svg": cast(
            bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True)
        ),
    }
