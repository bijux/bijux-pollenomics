"""Private historical endpoint and gap displays with explicit non-admission."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
import json
from typing import Any, cast
from xml.etree import ElementTree as ET

from ...swedish_source_use.neotoma_json import native_json_text


def event_strips_svg(
    site: dict[str, Any], cells: list[dict[str, Any]], metadata: dict[str, Any]
) -> bytes:
    """Mark every source sample independently; an unknown cell cannot join runs."""
    datasets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in cells:
        if row["site_id"] == site["site_id"]:
            datasets[row["dataset_id"]].append(row)
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 1200 {180 + 105 * max(1, len(datasets))}",
            "role": "img",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = f"{site['site_id']}: historical lookup record support"
    ET.SubElement(svg, "metadata").text = json.dumps(metadata, sort_keys=True)

    def text(x: int, y: int, value: str, size: int = 14) -> None:
        ET.SubElement(
            svg,
            "text",
            {
                "x": str(x),
                "y": str(y),
                "font-size": str(size),
                "font-family": "sans-serif",
            },
        ).text = value

    text(
        20,
        30,
        "Historical unreviewed lookup detections, not approved cereal classes or cultivation",
        19,
    )
    text(
        20,
        57,
        "Source depth (cm), increasing right; datasets remain separate. No line connects cells.",
    )
    text(
        20,
        82,
        "Filled circle: reported positive. Hollow circle: zero in a present channel. Cross: unknown source cell.",
    )
    text(
        20,
        107,
        "Unknowns break reported runs. Calendar duration and farming onset are not inferred.",
    )
    for index, (dataset, rows) in enumerate(sorted(datasets.items())):
        top = 155 + index * 105
        text(20, top, dataset)
        valid = [row for row in rows if row["depth"] is not None]
        if not valid:
            text(
                20,
                top + 30,
                "No qualified depth; inspect the complete sample inventory",
            )
            continue
        lower, upper = (
            min(Decimal(str(row["depth"])) for row in valid),
            max(Decimal(str(row["depth"])) for row in valid),
        )
        extent = upper - lower or Decimal(1)
        for row in valid:
            x = 80 + 1040 * float((Decimal(str(row["depth"])) - lower) / extent)
            y = top + 30
            status = row["historical_status"]
            if status in {"reported_positive", "reported_zero_in_present_channel"}:
                mark = ET.SubElement(
                    svg,
                    "circle",
                    {
                        "cx": str(x),
                        "cy": str(y),
                        "r": "3",
                        "fill": "#087769" if status == "reported_positive" else "none",
                        "stroke": "#087769",
                    },
                )
            else:
                mark = ET.SubElement(
                    svg,
                    "path",
                    {
                        "d": f"M{x - 2},{y - 2}l4,4m-4,0l4,-4",
                        "stroke": "#8c6b40",
                        "fill": "none",
                    },
                )
            ET.SubElement(mark, "title").text = native_json_text(
                {
                    key: row.get(key)
                    for key in (
                        "sample_id",
                        "depth",
                        "historical_status",
                        "positive_observation_ids",
                    )
                }
            )
        text(80, top + 58, f"{lower:g} cm")
        text(1010, top + 58, f"{upper:g} cm")
        text(
            20,
            top + 80,
            f"{len(rows)} source samples; {len(rows) - len(valid)} lack qualified depth",
        )
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def endpoint_support_svg(review: dict[str, Any], metadata: dict[str, Any]) -> bytes:
    """Expose each model's exact native endpoint witness counts without pooling."""
    pairs = review["pairs"]
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 1350 {180 + 27 * len(pairs)}",
            "role": "img",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = "Historical source-point endpoint witnesses under an unreviewed lookup"
    ET.SubElement(svg, "metadata").text = json.dumps(metadata, sort_keys=True)
    lines = [
        "Historical lookup only: native labels and source point ages; no approved cereal crosswalk or chronology.",
        "Older [100,350) BP; younger [0,100) BP. No source interval is clipped. Missing rows are never measured zeros.",
        "Each row preserves dataset and model ownership. Witness sample IDs and native occurrence IDs remain in CSV peers.",
    ]
    for index, value in enumerate(lines):
        ET.SubElement(
            svg,
            "text",
            {
                "x": "20",
                "y": str(30 + 28 * index),
                "font-family": "sans-serif",
                "font-size": "16",
            },
        ).text = value
    for index, row in enumerate(pairs):
        value = f"{row['site_id']} | {row['dataset_id']} | {row['chronology_id']} | older {len(row['older']['positive_sample_ids'])}/{row['older']['sample_count']} | younger {len(row['younger']['positive_sample_ids'])}/{row['younger']['sample_count']} | {row['pattern']}"
        ET.SubElement(
            svg,
            "text",
            {
                "x": "20",
                "y": str(140 + 27 * index),
                "font-family": "monospace",
                "font-size": "12",
            },
        ).text = value
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))
