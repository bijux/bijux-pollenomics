"""Render private source-age support without selecting a chronology."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal, localcontext
from html import escape
import math
from typing import Any


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number) or (number == 0 and value != 0):
        return None
    return number


def _position(
    value: float, lower: float, upper: float, start: float, width: float
) -> float:
    if lower == upper:
        return start + width / 2
    with localcontext() as context:
        context.prec = 50
        low = Decimal.from_float(lower)
        fraction = (Decimal.from_float(value) - low) / (Decimal.from_float(upper) - low)
    return start + width * float(fraction)


def age_depth_svg(
    site: Mapping[str, Any], samples: Sequence[Mapping[str, Any]]
) -> bytes:
    """Show source age points on source depth; never interpolate or select a model."""
    identity = str(site["site_id"])
    names = site.get("source_site_names", [])
    title = " / ".join(str(name) for name in names) if names else identity
    rows = [row for row in samples if row["site_id"] == identity]
    points: list[tuple[float, float, str, str]] = []
    depths: list[float] = []
    unplottable = 0
    for row in rows:
        support = row.get("chronology_source_support")
        depth_field = support.get("depth") if isinstance(support, dict) else None
        depth = (
            _finite_number(depth_field.get("value"))
            if isinstance(depth_field, dict) and depth_field.get("present") is True
            else None
        )
        if depth is None:
            unplottable += 1
            continue
        depths.append(depth)
        claims = row.get("source_age_claims")
        if not isinstance(claims, list):
            continue
        for claim in claims:
            age = _finite_number(claim.get("source_age_value"))
            age_type = claim.get("source_age_type")
            if age is not None and isinstance(age_type, str) and age_type:
                points.append((depth, age, age_type, str(row["sample_id"])))
            elif claim.get("source_age_value") is not None:
                unplottable += 1
    age_types = sorted({point[2] for point in points})
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="520" viewBox="0 0 900 520" role="img">',
        f"<title>{escape(title)}: source age and depth evidence</title>",
        '<rect width="900" height="520" fill="white"/>',
        f'<text x="30" y="32" font-size="20">{escape(title)} — source age and depth evidence</text>',
        '<text x="30" y="57" font-size="14">Source claims only; no chronology selected or age admitted.</text>',
        f'<text x="30" y="80" font-size="13">Registered samples: {len(rows)}; source depth units are not asserted here.</text>',
        f"<desc>Plotted positions are approximate. Unplottable support or claims: {unplottable}; exact values remain in the private data.</desc>",
    ]
    if len(age_types) > 1:
        svg.append(
            '<text x="30" y="125">Multiple source age scales: plotted comparison withheld.</text>'
        )
    elif not depths:
        svg.append(
            '<text x="30" y="125">No permitted source depth support is available.</text>'
        )
    else:
        ymin, ymax = min(depths), max(depths)
        svg.append('<line x1="120" y1="110" x2="120" y2="435" stroke="#222"/>')
        svg.append(f'<text x="30" y="110" font-size="12">{ymin:.6g}</text>')
        svg.append(f'<text x="30" y="435" font-size="12">{ymax:.6g}</text>')
        svg.append('<text x="30" y="465" font-size="13">Source depth</text>')
        if not points:
            svg.append(
                '<text x="145" y="125">No numeric source age points. Missing age is not zero.</text>'
            )
            for depth in depths:
                y = _position(depth, ymin, ymax, 110, 325)
                svg.append(
                    f'<line x1="116" y1="{y:.2f}" x2="125" y2="{y:.2f}" stroke="#557"/>'
                )
        else:
            amin, amax = min(p[1] for p in points), max(p[1] for p in points)
            svg.append('<line x1="145" y1="435" x2="835" y2="435" stroke="#222"/>')
            svg.append(f'<text x="145" y="455" font-size="12">{amin:.6g}</text>')
            svg.append(f'<text x="800" y="455" font-size="12">{amax:.6g}</text>')
            svg.append(
                f'<text x="145" y="485" font-size="13">Source-reported age: {escape(age_types[0])}</text>'
            )
            for depth, age, _kind, sample in points:
                x = _position(age, amin, amax, 145, 690)
                y = _position(depth, ymin, ymax, 110, 325)
                svg.append(
                    f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="#285a79"><title>{escape(sample)}: source age {age:.6g}, source depth {depth:.6g}</title></circle>'
                )
    svg.append("</svg>")
    return ("\n".join(svg) + "\n").encode("utf-8")
