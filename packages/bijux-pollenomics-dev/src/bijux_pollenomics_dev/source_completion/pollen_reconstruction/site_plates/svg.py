"""Draw paginated source-scale vectors and an equivalent offline print document."""

from __future__ import annotations

from base64 import b64encode
from copy import deepcopy
from decimal import Decimal
from html import escape
from textwrap import wrap
from typing import Any
from xml.etree import ElementTree as ET

from ...swedish_source_use.neotoma_json import native_json_text
from .accessibility import description, text
from .layout import Panel
from .records import PlateRecords

WIDTH, HEIGHT = 595.276, 841.89
NS = "http://www.w3.org/2000/svg"


def _text(
    parent: ET.Element,
    x: float,
    y: float,
    value: str,
    size: float = 9,
    anchor: str = "start",
) -> None:
    ET.SubElement(
        parent,
        "text",
        {
            "x": str(x),
            "y": str(y),
            "font-size": str(size),
            "text-anchor": anchor,
            "fill": "#17243b",
        },
    ).text = value


def _tick(value: str) -> str:
    return value if len(value) <= 14 else "≈" + format(Decimal(value), ".4E")


def _lines(
    parent: ET.Element,
    x: float,
    y: float,
    value: str,
    *,
    width: int = 43,
    limit: int = 4,
    size: float = 8,
) -> None:
    lines = wrap(value, width=width) or [""]
    for i, line in enumerate(lines[:limit]):
        _text(
            parent,
            x,
            y + i * (size + 3),
            line + (" … [table]" if i == limit - 1 and len(lines) > limit else ""),
            size,
        )


def _link(parent: ET.Element, row: dict[str, Any]) -> ET.Element:
    return ET.SubElement(
        parent,
        "a",
        {
            "id": row["figure_row_id"],
            "data-row-id": row["figure_row_id"],
            "href": row["table"] + "#" + row["figure_row_id"],
            "aria-label": description(row),
        },
    )


def _panel(parent: ET.Element, panel: Panel, x: float, y: float) -> None:
    ET.SubElement(
        parent,
        "rect",
        {
            "x": str(x),
            "y": str(y),
            "width": "255",
            "height": "218",
            "fill": "white",
            "stroke": "#9ba8b0",
        },
    )
    _lines(parent, x + 8, y + 15, panel.title, limit=2, size=10)
    if (
        panel.role == "observed"
        and panel.depth_min is not None
        and any(row["plot_x"] is not None for row in panel.rows)
    ):
        left, top, width, height = x + 40, y + 65, 195, 100
        ET.SubElement(
            parent,
            "path",
            {
                "d": f"M{left},{top}v{height}h{width}",
                "fill": "none",
                "stroke": "#17243b",
            },
        )
        _lines(
            parent,
            x + 8,
            y + 47,
            f"{text(panel.rows[0]['dataset_id'])}; unit {panel.unit}",
            limit=1,
            size=8.5,
        )
        _text(
            parent,
            left,
            top - 5,
            "Scale maximum: " + _tick(panel.value_max or "0"),
            8.5,
        )
        _text(parent, left - 10, top + height, "0", 9)
        if panel.depth_min == panel.depth_max:
            _text(
                parent, left + width / 2, y + 189, _tick(panel.depth_min), 9, "middle"
            )
        else:
            _text(parent, left, y + 189, _tick(panel.depth_min), 9)
            _text(
                parent, left + width, y + 189, _tick(panel.depth_max or "0"), 9, "end"
            )
        _text(parent, left + 45, y + 203, "Depth / " + panel.depth_unit, 9)
        for row in panel.rows:
            if row["plot_x"] is None:
                continue
            point = _link(parent, row)
            px, py = left + width * row["plot_x"], top + height * (1 - row["plot_y"])
            if row["marker"] == "unknown":
                ET.SubElement(
                    point,
                    "path",
                    {
                        "d": f"M{px - 2},{py - 2}l4,4m-4,0l4,-4",
                        "stroke": "#8e4b16",
                        "fill": "none",
                    },
                )
            else:
                ET.SubElement(
                    point,
                    "circle",
                    {
                        "cx": str(px),
                        "cy": str(py),
                        "r": "2",
                        "fill": "white" if row["marker"] == "zero" else "#176b87",
                        "stroke": "#17243b",
                    },
                )
            ET.SubElement(point, "title").text = native_json_text(
                {
                    k: row[k]
                    for k in (
                        "figure_row_id",
                        "sample_id",
                        "value",
                        "source_unit",
                        "depth",
                        "depth_unit",
                        "status",
                    )
                }
            )
    else:
        for i, row in enumerate(panel.rows[:3]):
            group = _link(parent, row)
            value = (
                f"{text(row['sample_id'])}: {text(row['source_age_json'])}"
                if panel.role == "source_age_support"
                else f"{row['status']}: {text(row['reason'])}"
            )
            _lines(group, x + 8, y + 52 + i * 50, value, width=48, limit=4, size=8.5)
    _text(
        parent, x + 8, y + 215, "Exact rows/reasons: table; ≈ abbreviated axis label", 8
    )


def vector_documents(
    records: PlateRecords,
    panels: tuple[Panel, ...],
    font: bytes,
    metadata: dict[str, Any],
) -> tuple[bytes, bytes]:
    """Use the identical page vectors for SVG and the browser's PDF input."""
    font_css = (
        "@font-face{font-family:SitePlate;src:url(data:font/ttf;base64,"
        + b64encode(font).decode()
        + ")}text{font-family:SitePlate}"
    )
    pages = []
    count = (len(panels) + 5) // 6
    for page in range(count):
        group = ET.Element("g", {"data-page": str(page + 1)})
        _lines(group, 30, 28, records.name, width=80, limit=3, size=12)
        _text(
            group,
            30,
            77,
            f"{records.site_id}; {records.sample_count} registered samples; page {page + 1}/{count}",
            9,
        )
        _text(
            group,
            30,
            94,
            "Private early observation plate; source ages unselected; model/contrast panels unavailable.",
            8,
        )
        _text(
            group,
            30,
            109,
            "Filled: positive; open: explicit zero; cross below axis: unknown. No lines connect observations.",
            7.5,
        )
        for index, panel in enumerate(panels[page * 6 : page * 6 + 6]):
            _panel(group, panel, 30 + (index % 2) * 280, 125 + (index // 2) * 225)
        _text(
            group,
            30,
            827,
            "Native units remain separate. Tables retain exact rows, refusals and all nonplotted observations.",
            7,
        )
        pages.append(group)
    root = ET.Element(
        "svg",
        {
            "xmlns": NS,
            "width": "210mm",
            "height": f"{297 * count}mm",
            "viewBox": f"0 0 {WIDTH} {HEIGHT * count}",
            "role": "img",
        },
    )
    ET.SubElement(root, "title").text = (
        records.name + ": early source observation plates"
    )
    ET.SubElement(
        root, "desc"
    ).text = "Private native-depth observations and source age support. No selected chronology or fitted reconstruction. Every data mark links to its accessible row table; zeros and unknowns have distinct shapes."
    ET.SubElement(root, "style").text = font_css
    ET.SubElement(root, "metadata").text = native_json_text(metadata)
    for i, group in enumerate(pages):
        copy = deepcopy(group)
        copy.set("transform", f"translate(0 {HEIGHT * i})")
        root.append(copy)
    print_pages = []
    for group in pages:
        page_svg = ET.Element(
            "svg",
            {
                "xmlns": NS,
                "viewBox": f"0 0 {WIDTH} {HEIGHT}",
                "width": "210mm",
                "height": "297mm",
            },
        )
        page_svg.append(deepcopy(group))
        print_pages.append(
            '<section class="page">'
            + ET.tostring(page_svg, encoding="unicode")
            + "</section>"
        )
    printing = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; font-src data:;"><title>'
        + escape(records.name)
        + "</title><style>"
        + font_css
        + "@page{size:A4;margin:0}html,body{margin:0;padding:0}.page{width:210mm;height:297mm;break-after:page}.page:last-child{break-after:auto}svg{display:block}</style><body>"
        + "".join(print_pages)
        + "</body></html>"
    ).encode()
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), printing
