"""Draw native-unit depth scatter panels without connecting missing samples."""

from __future__ import annotations

from collections import defaultdict
from decimal import MAX_EMAX, MIN_EMIN, Context, Decimal, localcontext
import json
from typing import Any, cast
from xml.etree import ElementTree as ET

from ...swedish_source_use.neotoma_json import native_json_text


def depth_axis(values: list[Decimal]) -> tuple[Decimal, Decimal, list[float]]:
    """Keep source depths exact while bounding the derived drawing coordinates."""
    if not values or any(not value.is_finite() for value in values):
        raise ValueError("A depth axis requires finite source values")
    lower, upper = min(values), max(values)
    if lower == upper:
        return lower, upper, [0.0] * len(values)
    precision = max(50, max(len(value.as_tuple().digits) for value in values) + 10)
    with localcontext(Context(prec=precision, Emin=MIN_EMIN, Emax=MAX_EMAX)):
        # Normalize before subtraction so finite source exponents cannot overflow
        # the axis extent. Only derived drawing positions become binary64.
        magnitude = max(value.copy_abs() for value in values)
        normalized = [value / magnitude for value in values]
        left = min(normalized)
        extent = max(normalized) - left
        positions = [float((value - left) / extent) for value in normalized]
    return lower, upper, positions


def svg_bytes(
    site: dict[str, Any], rows: list[dict[str, Any]], metadata: dict[str, Any]
) -> bytes:
    """Use one panel per source dataset/variable, including explicit zero markers."""
    panels: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if (
            row.get("native_pollen_status") == "literal_source_pollen"
            or row["observation_status"] == "unreported_not_measured_zero"
        ):
            panels[(row["dataset_id"], row["variable_id"])].append(row)
    height = 240 + 210 * max(1, (len(panels) + 2) // 3)
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 1380 {height}",
            "role": "img",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = f"{site['site_id']}: native source pollen at documented depths"
    ET.SubElement(
        svg, "desc"
    ).text = "Literal source channels, not approved cereal/open-land classes or vegetation cover. No lines join observations. Crosses are unreported cells; hollow circles are recorded zeros. Source units and datasets are separate."
    ET.SubElement(svg, "metadata").text = json.dumps(
        metadata, sort_keys=True, ensure_ascii=False
    )

    def text(x: int | float, y: int | float, value: str, size: int = 14) -> None:
        ET.SubElement(
            svg,
            "text",
            {
                "x": str(x),
                "y": str(y),
                "font-family": "sans-serif",
                "font-size": str(size),
            },
        ).text = value

    text(
        20,
        30,
        f"{site['site_id']} {' | '.join(site.get('source_site_names', []))} / {'|'.join(site['country_codes'])} / latitude {site['latitude_band']}",
        19,
    )
    text(
        20,
        58,
        f"{site['sample_count']} registered samples; {site['depth_sample_count']} documented depth midpoints; {site['plotted_occurrences']} plotted source occurrences",
    )
    text(
        20,
        83,
        "Native labels only: rye, other cereal and open-vegetation definitions remain unresolved. Percentages and cover are not computed.",
    )
    text(
        20,
        108,
        "Depth increases right (cm, provider contract); vertical axis is the literal source value/unit. No repeated archives are pooled.",
    )
    text(
        20,
        133,
        "Solid circles: positive source values. Hollow circles: explicit zeros. Crosses: unreported, never inferred zero.",
    )
    text(
        20,
        158,
        "Original terrestrial sum and stopping effort are unadmitted; numeric token precision does not establish measured precision.",
    )
    text(
        20,
        183,
        "Approved-age, cereal persistence, endpoint pooling and cultivation claims remain unavailable; inspect per-site status and source witnesses.",
    )
    if not panels:
        text(20, 245, site["depth_panel_status"], 17)
    for index, ((dataset, variable), values) in enumerate(sorted(panels.items())):
        x0, y0 = 20 + (index % 3) * 455, 235 + (index // 3) * 210
        first = values[0]
        label = str(first.get("source_reported_name") or variable)
        text(x0, y0, label, 15)
        text(x0, y0 + 20, f"{dataset} / unit {first.get('source_unit')!r}", 12)
        text(x0, y0 + 38, variable, 9)
        depths = [
            Decimal(str(row["depth"])) for row in values if row["depth"] is not None
        ]
        selected = [
            row
            for row in values
            if row["depth"] is not None
            and row["observation_status"] in {"reported_positive", "reported_zero"}
        ]
        positive_values = [Decimal(row["exact_numeric_value"]) for row in selected]
        if not depths:
            text(x0, y0 + 80, "Unavailable: no qualified native depth", 13)
            continue
        lo, hi, positions = depth_axis(depths)
        axis_positions = iter(positions)
        scale = max(positive_values, default=Decimal(0)) or Decimal(1)
        ET.SubElement(
            svg,
            "path",
            {
                "d": f"M {x0 + 35} {y0 + 50} v 105 h 375",
                "fill": "none",
                "stroke": "#777",
            },
        )
        text(x0, y0 + 65, f"{scale:g}", 10)
        text(x0 + 35, y0 + 175, f"{lo:g} cm", 11)
        text(x0 + 335, y0 + 175, f"{hi:g} cm", 11)
        for row in values:
            if row["depth"] is None:
                continue
            x = x0 + 35 + 375 * next(axis_positions)
            if row["observation_status"] in {"reported_positive", "reported_zero"}:
                value = Decimal(row["exact_numeric_value"])
                y = y0 + 155 - 100 * float(value / scale)
                point = ET.SubElement(
                    svg,
                    "circle",
                    {
                        "cx": str(x),
                        "cy": str(y),
                        "r": "2.5",
                        "fill": "none" if value == 0 else "#146b8c",
                        "stroke": "#146b8c",
                    },
                )
            else:
                y = y0 + 155
                point = ET.SubElement(
                    svg,
                    "path",
                    {
                        "d": f"M{x - 2},{y - 2}l4,4m-4,0l4,-4",
                        "stroke": "#ad6326",
                        "fill": "none",
                    },
                )
            ET.SubElement(point, "title").text = native_json_text(
                {
                    key: row.get(key)
                    for key in (
                        "observation_id",
                        "sample_id",
                        "depth",
                        "exact_numeric_value",
                        "observation_status",
                        "reader_count_status",
                    )
                }
            )
        text(
            x0 + 35,
            y0 + 195,
            f"{len(selected)} numeric occurrences; {sum(row['depth'] is None for row in values)} cells without qualified depth",
            10,
        )
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def unavailable_events_svg(site: dict[str, Any], metadata: dict[str, Any]) -> bytes:
    """Refuse unsupported cereal events without suppressing native depth panels."""
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 1100 120",
            "role": "img",
        },
    )
    ET.SubElement(svg, "title").text = f"{site['site_id']}: cereal events unavailable"
    ET.SubElement(svg, "metadata").text = json.dumps(metadata, sort_keys=True)
    for index, line in enumerate(
        (
            site["site_id"],
            "Cereal recurrence unavailable: unresolved taxon, reporting and chronology conventions.",
            "Native source depth observations remain available separately; missing cells are not measured zeros.",
        )
    ):
        ET.SubElement(
            svg,
            "text",
            {
                "x": "20",
                "y": str(30 + 30 * index),
                "font-family": "sans-serif",
                "font-size": "16",
            },
        ).text = line
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))
