"""Render private reporting status and explicitly synthetic effort controls."""

from __future__ import annotations

import json
from typing import Any, cast
from xml.etree import ElementTree as ET

from .effort import binomial_detection
from .reporting import STATUSES


def _svg(title: str, width: int, height: int, description: str) -> ET.Element:
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 {width} {height}",
            "role": "img",
        },
    )
    ET.SubElement(svg, "title").text = title
    ET.SubElement(svg, "desc").text = description
    return svg


def _text(svg: ET.Element, x: int, y: int, text: str, size: int = 14) -> None:
    ET.SubElement(
        svg,
        "text",
        {"x": str(x), "y": str(y), "font-family": "sans-serif", "font-size": str(size)},
    ).text = text


def status_raster(summary: dict[str, Any], metadata: dict[str, Any]) -> bytes:
    """Display query-slot counts by site; zero and unknown use distinct marks."""
    statuses = sorted(STATUSES)
    height = 200 + 28 * len(summary["site_totals"])
    svg = _svg(
        "Private source reporting status by registered site",
        1520,
        height,
        "Sample-by-concept query slots, not identified cereals or independent grains. Filled disks mean positive, hollow circles recorded zero, crosses unknown or unavailable. Counts are source-augmented; native totals and separate model windows accompany the figure.",
    )
    ET.SubElement(svg, "metadata").text = json.dumps(metadata, sort_keys=True)
    _text(
        svg,
        20,
        28,
        "Source reporting query slots; identification remains unresolved",
        20,
    )
    _text(
        svg,
        20,
        54,
        "Registered-source frame, not an all-Sweden census. Recovered original zeros do not rewrite native sparse nonreports.",
    )
    _text(
        svg,
        20,
        78,
        "Native/model totals: status-totals.json. Unassessed age use means unavailable window, never zero.",
    )
    for column, status in enumerate(statuses):
        _text(svg, 225 + 155 * column, 108, status.replace("_", " "), 12)
    for index, site in enumerate(summary["site_totals"]):
        y = 140 + 28 * index
        _text(svg, 20, y, site["site_id"], 12)
        for column, status in enumerate(statuses):
            x = 235 + 155 * column
            count = site["source_augmented"][status]
            group = ET.SubElement(
                svg,
                "g",
                {
                    "data-site-id": site["site_id"],
                    "data-reporting-status": status,
                    "data-query-slots": str(count),
                    "role": "img",
                    "aria-label": f"{site['site_id']}: {status}, {count} query slots",
                },
            )
            if count:
                if status in {"recorded_positive", "recorded_zero", "implicit_zero"}:
                    ET.SubElement(
                        group,
                        "circle",
                        {
                            "cx": str(x),
                            "cy": str(y - 4),
                            "r": "5",
                            "fill": "#155e75"
                            if status == "recorded_positive"
                            else "none",
                            "stroke": "#155e75",
                            "stroke-width": "2",
                            **(
                                {"stroke-dasharray": "2 2"}
                                if status == "implicit_zero"
                                else {}
                            ),
                        },
                    )
                else:
                    ET.SubElement(
                        group,
                        "path",
                        {
                            "d": f"M{x - 4},{y - 8} l8,8 M{x - 4},{y} l8,-8",
                            "stroke": "#92400e",
                            "stroke-width": "2",
                        },
                    )
            _text(group, x + 12, y, str(count) if count else "—", 12)
    _text(
        svg,
        20,
        height - 20,
        "Positive: filled disk. Recorded zero: hollow circle. Implicit zero: dashed circle. Unknown: cross. — no slots in that state.",
        13,
    )
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def effort_rows(inventory: dict[str, Any]) -> list[dict[str, Any]]:
    """Retain every sample; unqualified effort yields no numerical probability."""
    rows = []
    for row in inventory["rows"]:
        if row["native_taxon_id"] == 3926:
            rows.append(
                {
                    key: row[key]
                    for key in (
                        "row_id",
                        "sample_id",
                        "dataset_id",
                        "site_id",
                        "native_taxon_id",
                        "native_status",
                        "reporting_status",
                        "observed_panel_sums_json",
                        "terrestrial_denominator_status",
                        "independent_trials",
                        "detection_probability",
                        "effort_status",
                    )
                }
            )
    if len(rows) != len(inventory["samples"]):
        raise ValueError("Effort ledger requires every sample's literal3926 query")
    for row in rows:
        row.update(
            scope="actual_source_reporting_no_original_effort_or_complete_protocol",
            target_proportion=None,
            common_effort_probability=None,
            units="source-unit subtotal is not independent pollen trials",
        )
    return rows


def effort_controls() -> list[dict[str, Any]]:
    """Named independent-binomial assumptions are controls, not observations."""
    return [
        {
            "scope": "synthetic_independent_binomial_control",
            "target_proportion": p,
            "independent_trials": n,
            "detection_probability": binomial_detection(p, n),
            "common_effort_trials": 100,
            "common_effort_probability": binomial_detection(p, 100),
        }
        for p in (0.001, 0.01, 0.05)
        for n in (100, 1000)
    ]


def effort_curves(metadata: dict[str, Any]) -> bytes:
    """Plot a declared hypothetical sampling law with no source-limit claim."""
    svg = _svg(
        "Synthetic independent-trial detection sensitivity",
        1000,
        600,
        "Assumed fixed proportions under independent binomial sampling; not source detection limits or cultivated area. Source effort is unavailable. Unmeasured and sparse unqualified records do not enter an effort denominator.",
    )
    ET.SubElement(svg, "metadata").text = json.dumps(metadata, sort_keys=True)
    _text(svg, 20, 30, "Synthetic controls only: probability = 1 − (1 − p)^N", 20)
    _text(
        svg,
        20,
        55,
        "No original independent N or complete cereal-reporting protocol is inferred from reported row sums.",
    )
    for index, (p, color) in enumerate(
        ((0.001, "#155e75"), (0.01, "#92400e"), (0.05, "#6b21a8"))
    ):
        points = " ".join(
            f"{80 + n * 0.8:.4f},{480 - 380 * binomial_detection(p, n):.4f}"
            for n in range(1, 1001, 10)
        )
        ET.SubElement(
            svg,
            "polyline",
            {
                "points": points,
                "fill": "none",
                "stroke": color,
                "stroke-width": "2",
                "data-assumed-proportion": str(p),
            },
        )
        _text(svg, 880, 100 + 25 * index, f"p={p}", 13)
    ET.SubElement(
        svg, "path", {"d": "M80,100 V480 H880", "fill": "none", "stroke": "black"}
    )
    for x, y, text in (
        (20, 100, "1.0"),
        (20, 480, "0.0"),
        (80, 505, "1"),
        (835, 505, "1,000"),
        (250, 535, "Independent trials N (assumed, not source effort)"),
    ):
        _text(svg, x, y, text)
    _text(
        svg,
        20,
        570,
        "Equal p: compare N=100 and N=1000. Common-effort sensitivity fixes N=100.",
    )
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def parquet_bytes(rows: list[dict[str, Any]], metadata: dict[str, Any]) -> bytes:
    """Use explicit null-capable fields independent of the retained value mix."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    if not rows or any(set(row) != set(rows[0]) for row in rows):
        raise ValueError("Observability table is empty or has inconsistent columns")
    integers = {"native_taxon_id", "original_row_index", "independent_trials"}
    schema = pa.schema(
        [
            pa.field(
                name,
                pa.int64()
                if name in integers
                else pa.float64()
                if name == "detection_probability"
                else pa.string(),
            )
            for name in sorted(rows[0])
        ]
    )
    table = pa.Table.from_pylist(rows, schema=schema).replace_schema_metadata(
        {b"bijux.cereal_observability": json.dumps(metadata, sort_keys=True).encode()}
    )
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="zstd")
    return cast(bytes, stream.getvalue().to_pybytes())
