"""Render exact selection denominators and a schematic latitude-band view."""

from __future__ import annotations

import csv
from html import escape
import io
from typing import Any

from ...swedish_source_use.neotoma_json import native_json_text


def table(rows: list[dict[str, Any]]) -> bytes:
    """Keep source-site, sample and request counts in separate columns."""
    journal = io.StringIO(newline="")
    writer = csv.DictWriter(journal, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(
        {
            key: native_json_text(value) if isinstance(value, dict) else value
            for key, value in row.items()
        }
        for row in rows
    )
    return journal.getvalue().encode()


def figure(rows: list[dict[str, Any]]) -> bytes:
    """Show site denominators by released latitude bands without private coordinates."""
    bands = {
        "at or north of 67 degrees north": "≥67° N",
        "[64,67) degrees north": "64–67° N",
        "[61,64) degrees north": "61–64° N",
        "[58,61) degrees north": "58–61° N",
        "[55,58) degrees north": "55–58° N",
        "south of 55 degrees north": "South of 55° N",
        "unresolved": "Latitude unresolved",
    }
    columns = (
        ("registered", "Registered"),
        ("native_depth", "Native depth"),
        ("preliminary_screen", "Screened"),
        ("historical_endpoint_pair", "Paired"),
        ("both_positive_sensitivity", "Both-positive filter"),
        ("regional", "Regional attempted"),
        ("local", "Local attempted"),
    )
    positions = [207 + index * 138 for index in range(len(columns))]
    grid = {
        (row["stratum"], row["stage"]): row
        for row in rows
        if row["country_status"] == "SE" and row["stratum_axis"] == "latitude_band"
    }
    unassigned = next(
        (
            row
            for row in rows
            if row["country_status"] == "UNASSIGNED"
            and row["stratum_axis"] == "source_frame"
            and row["stage"] == "registered"
        ),
        None,
    )
    height = 153 + len(bands) * 34
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" viewBox="0 0 1190 {height}">',
        '<title id="title">Selection through the Swedish registered source frame</title>',
        '<desc id="desc">Schematic latitude bands show source-site counts over the same initial denominator. No private coordinates or land-area assumptions are used.</desc>',
        f'<rect width="1190" height="{height}" fill="white"/><g font-family="sans-serif" font-size="13" fill="#19343a">',
        '<text x="14" y="23" font-size="18" font-weight="bold">Swedish source-site selection by latitude band</text>',
        '<text x="14" y="48">Initial source-site denominator remains fixed in each band. Both-positive is an outcome-conditioned diagnostic.</text>',
    ]
    for x, (_, label) in zip(positions, columns, strict=True):
        svg.append(f'<text x="{x}" y="78" font-weight="bold">{escape(label)}</text>')
    for index, (band, label) in enumerate(bands.items()):
        y = 93 + index * 34
        svg.extend(
            (
                f'<rect x="12" y="{y}" width="1152" height="29" fill="#edf5f2"/>',
                f'<text x="20" y="{y + 18}">{escape(label)}</text>',
            )
        )
        for x, (stage, _) in zip(positions, columns, strict=True):
            record = grid.get((band, stage))
            if record is None or record["initial_sites"] == 0:
                value = "No registered sites"
            elif stage in {"regional", "local"}:
                attempted = (
                    record["retained_sites"] + record["attempted_unsuccessful_sites"]
                )
                value = f"{attempted}/{record['initial_sites']}"
            else:
                value = f"{record['retained_sites']}/{record['initial_sites']}"
            svg.append(f'<text x="{x}" y="{y + 18}">{value}</text>')
    if unassigned is not None:
        svg.append(
            f'<text x="14" y="{height - 23}">Separate country-unassigned source frame: {unassigned["initial_sites"]} sites and {unassigned["initial_samples"]} samples.</text>'
        )
    svg.append("</g></svg>\n")
    return "\n".join(svg).encode()
