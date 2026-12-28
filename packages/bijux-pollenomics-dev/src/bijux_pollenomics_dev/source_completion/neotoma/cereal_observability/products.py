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
            "width": str(width),
            "height": str(height),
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
    """Export inline synthetic data through Altair's offline SVG renderer."""
    import altair as alt  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import vl_convert as vlc  # type: ignore[import-not-found,import-untyped,unused-ignore]

    values = [
        {
            "independent_trials": n,
            "probability": binomial_detection(p, n),
            "assumed_proportion": str(p),
        }
        for p in (0.001, 0.01, 0.05)
        for n in range(1, 1001)
    ]
    chart = (
        alt.Chart(alt.InlineData(values=values))
        .mark_line()
        .encode(
            x=alt.X(
                "independent_trials:Q",
                title="Independent trials N (assumed, not source effort)",
                scale=alt.Scale(domain=[1, 1000]),
            ),
            y=alt.Y(
                "probability:Q",
                title="Probability of at least one detection",
                scale=alt.Scale(domain=[0, 1]),
            ),
            color=alt.Color("assumed_proportion:N", title="Assumed p"),
        )
        .properties(
            width=800,
            height=380,
            title=alt.Title(
                "Synthetic independent-binomial controls only",
                subtitle=[
                    "No original independent N or complete source-reporting protocol is inferred.",
                    "Common effort fixes N=100; these are not source limits or cultivated area.",
                ],
            ),
            usermeta=metadata,
        )
    )
    spec = chart.to_dict()
    spec.pop("$schema", None)
    # Flatten Altair's named local values; no remote dataset is admitted.
    if "name" in spec["data"]:
        name = spec["data"]["name"]
        spec["data"] = {"values": spec.pop("datasets")[name]}
    rendered = vlc.vegalite_to_svg(spec, allowed_base_urls=[])
    if not isinstance(rendered, str):
        raise ValueError("Offline SVG exporter returned no SVG text")
    root = ET.fromstring(rendered)
    root.set("role", "img")
    ET.SubElement(root, "{http://www.w3.org/2000/svg}metadata").text = json.dumps(
        {"source": metadata, "synthetic_vegalite_spec": spec}, sort_keys=True
    )
    return cast(bytes, ET.tostring(root, encoding="utf-8", xml_declaration=True))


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


def private_index(summary: dict[str, Any], metadata: dict[str, Any]) -> bytes:
    """Keep tall private figures at natural size with accessible count tables."""
    from html import escape

    sections = []
    statuses = sorted(STATUSES)
    for key, label in (
        ("native", "Native source reporting"),
        (
            "source_augmented",
            "Source reporting with independently recovered original cells",
        ),
    ):
        header = "".join(
            f"<th scope='col'>{escape(status.replace('_', ' '))}</th>"
            for status in statuses
        )
        rows = "".join(
            "<tr><th scope='row'>"
            + escape(site["site_id"])
            + "</th>"
            + "".join(f"<td>{site[key][status]}</td>" for status in statuses)
            + "</tr>"
            for site in summary["site_totals"]
        )
        sections.append(
            f"<section><h2>{escape(label)}</h2><div class='viewport' tabindex='0' role='region' aria-label='{escape(label)} count table'><table><caption>Sample-by-concept query slots, not grains or identified cereals</caption><thead><tr><th scope='col'>Registered source site</th>{header}</tr></thead><tbody>{rows}</tbody></table></div></section>"
        )
    text = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Private source reporting observability</title><style>body{font:16px/1.5 sans-serif;max-width:1600px;margin:auto;padding:1rem}.viewport{overflow:auto;max-height:80vh;border:1px solid #666;margin:1rem 0}.viewport:focus{outline:3px solid #155e75}.viewport img{display:block;max-width:none}table{border-collapse:collapse;min-width:1300px}th,td{padding:.5rem;border:1px solid #aaa;text-align:right;white-space:nowrap}th:first-child{text-align:left}caption{text-align:left;font-weight:bold}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>Private source reporting observability</h1><p>Source reporting and disputed identification are separate. A recorded zero is not ecological absence; a sparse nonreport is unknown. Window totals retain alternative models and unassigned samples rather than inventing calendar membership.</p><p>These files do not authorize public raw-data export. Original table: Thomas Giesecke, European Pollen Database and PANGAEA, CC-BY-NC-3.0, named local noncommercial review. No approved cereal taxonomy, cultivation decision or calendar model is claimed.</p><h2>Status raster</h2><p>Natural-size figure; scroll or use the keyboard in the named region. Filled disk: reported positive; hollow circle: recorded zero; cross: unknown or unavailable. Counts are query slots.</p><div class="viewport" role="region" aria-label="Natural-size status raster" tabindex="0"><img src="status-raster.svg" alt="Source-augmented reporting status counts; the two tables below provide exact native and source-augmented totals"></div><h2>Effort controls</h2><p>Numerical curves are synthetic independent-binomial assumptions only. Actual independent effort and complete reporting protocols are unavailable; actual probabilities are null rather than zero.</p><div class="viewport" role="region" aria-label="Synthetic effort curves" tabindex="0"><img src="effort-curves.svg" alt="Synthetic independent-trial curves for three assumed proportions"></div>"""
    links = "".join(
        f"<li><a href='{name}'>{name}</a></li>"
        for name in (
            "cereal-observability.parquet",
            "detection-effort.csv",
            "status-totals.json",
            "recovery-priority.json",
            "persistence.json",
            "source-review.json",
            "effort-controls.json",
        )
    )
    text += (
        "".join(sections)
        + "<h2>Private evidence and provenance</h2><ul>"
        + links
        + "</ul><p>Authenticate the bundle with the independently supplied manifest SHA256 before using its reader. A valid issued hash is not a fresh permission or scientific approval.</p><pre>"
        + escape(json.dumps(metadata, ensure_ascii=False, sort_keys=True, indent=2))
        + "</pre></html>"
    )
    return text.encode()
