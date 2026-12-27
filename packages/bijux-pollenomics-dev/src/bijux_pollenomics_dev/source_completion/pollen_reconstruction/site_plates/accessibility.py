"""Expose the same source rows without colour, hover or inferred missing values."""

from __future__ import annotations

from html import escape
from typing import Any

from ...swedish_source_use.neotoma_json import native_json_text
from .layout import Panel
from .records import PlateRecords

STYLE = "body{font:16px/1.55 system-ui,sans-serif;color:#17243b;background:white;max-width:76rem;margin:auto;padding:1rem}a{color:#005a80}a:focus,.table-scroll:focus{outline:3px solid #982900}table{border-collapse:collapse;min-width:90rem}th,td{border:1px solid #667;padding:.45rem;text-align:left;vertical-align:top}thead th{white-space:nowrap}th:nth-child(1),td:nth-child(1){min-width:10rem}th:nth-child(2),td:nth-child(2){min-width:14rem}th:nth-child(3),td:nth-child(3){min-width:17rem}th:nth-child(4),td:nth-child(4){min-width:18rem}th:nth-child(5),td:nth-child(5){min-width:24rem}th:nth-child(6),td:nth-child(6){min-width:22rem}th:nth-child(7),td:nth-child(7){min-width:20rem}th:nth-child(8),td:nth-child(8){min-width:16rem}.table-scroll{overflow-x:auto;max-width:100%;border:1px solid #667}.token{white-space:nowrap;font-variant-numeric:tabular-nums;overflow-wrap:normal;word-break:normal}.identifier{overflow-wrap:anywhere;font-size:.85rem}.owners{margin:0}.owners dt{font-weight:bold}.owners dd{margin:0 0 .35rem;overflow-wrap:anywhere}pre{white-space:pre;overflow-x:auto}nav{line-height:2}"


def text(value: Any) -> str:
    """Retain explicit missingness and structured source tokens in prose."""
    if value is None:
        return "unavailable / not reported"
    return native_json_text(value) if isinstance(value, (dict, list)) else str(value)


def description(row: dict[str, Any]) -> str:
    """State the distinction a reader must recover from every representation."""
    status = row["status"]
    if status == "reported_zero":
        return "Measured source zero (open circle); this is an explicit recorded value."
    if status == "reported_positive":
        return "Positive recorded source value (filled circle)."
    if status in {
        "unreported_not_measured_zero",
        "unreported_no_observation_rows",
        "source_value_unavailable",
    }:
        return "Unreported or unavailable value (cross below the zero axis); this is not a measured zero."
    if row["role"] == "source_age_support":
        return "Source age claim or chronology refusal; no selected calendar age is inferred."
    if row.get("source_status") in {"failed", "numerical_failure", "numerical_refusal"}:
        return "The source owner reports a failed fit; no numerical model value is available."
    return "Unavailable panel, not zero cover or absence of vegetation."


def _document(title: str, body: str) -> bytes:
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>{STYLE}</style></head><body><a href="#main">Skip to content</a><main id="main">{body}</main></body></html>'
    ).encode()


def _value_unit(value: Any, unit: Any) -> str:
    return (
        '<div>Value: <code class="token">'
        + escape(text(value))
        + '</code></div><div>Unit: <span class="token">'
        + escape(text(unit))
        + "</span></div>"
    )


def panel_table(records: PlateRecords, panel: Panel) -> bytes:
    """Keep exact number tokens readable in a labelled keyboard scroll region."""
    headings = (
        "Source value and unit",
        "Depth and unit",
        "State and meaning",
        "Sample and source owners",
        "Source age support",
        "Reason / next evidence",
        "Source locator",
        "Exact row identity",
    )
    header = "".join(f'<th scope="col">{h}</th>' for h in headings)
    body = []
    owner_labels = (
        ("site_id", "Site"),
        ("collection_unit_id", "Collection unit"),
        ("dataset_id", "Dataset"),
        ("sample_id", "Sample"),
        ("observation_id", "Observation"),
        ("chronology_id", "Chronology"),
        ("chronology_claim_id", "Chronology claim"),
        ("native_age_ordinal", "Native age ordinal"),
    )
    for row in panel.rows:
        owners = (
            '<dl class="owners">'
            + "".join(
                "<dt>"
                + name
                + '</dt><dd class="identifier">'
                + escape(text(row[key]))
                + "</dd>"
                for key, name in owner_labels
            )
            + "</dl>"
        )
        age = (
            (
                "<details><summary>Unreviewed source age payload</summary><pre>"
                + escape(row["source_age_json"])
                + "</pre></details>"
            )
            if row["source_age_json"] is not None
            else "Unavailable / not reported; no age inferred"
        )
        cells = [
            _value_unit(row["value"], row["source_unit"]),
            _value_unit(row["depth"], row["depth_unit"]),
            "<p>"
            + escape(description(row))
            + "</p><p>Source state: "
            + escape(text(row.get("source_status") or row["status"]))
            + "</p>",
            owners,
            age,
            escape(text(row["reason"])),
            '<code class="identifier">'
            + escape(text(row["source_locator"]))
            + "</code>",
        ]
        body.append(
            f'<tr id="{row["figure_row_id"]}">'
            + "".join("<td>" + cell + "</td>" for cell in cells)
            + '<th scope="row"><code class="identifier">'
            + escape(row["figure_row_id"])
            + "</code></th></tr>"
        )
    title = records.name + " — " + panel.title
    return _document(
        title,
        f'<h1>{escape(title)}</h1><p>Private source account. Native units remain separate. No approved ecological class, model or chronology is supplied by this table.</p><nav><a href="../plate.html">Plate overview</a> · <a href="../plates.svg">Vector figure</a> · <a href="../plates.pdf">Printable PDF</a> · <a href="../figure-data.csv">Exact companion rows</a></nav><p id="table-help">The table scrolls horizontally. Focus its labelled region and use the left/right arrow keys. Exact numeric tokens and units do not wrap; source identities remain available in full.</p><div class="table-scroll" tabindex="0" role="region" aria-label="Source rows for {escape(panel.title, quote=True)}" aria-describedby="table-help"><table><caption>{escape(panel.title)}; source unit {escape(panel.unit)}; depth unit {escape(panel.depth_unit)}</caption><thead><tr>{header}</tr></thead><tbody>'
        + "".join(body)
        + "</tbody></table></div>",
    )


def overview(records: PlateRecords, panels: tuple[Panel, ...]) -> bytes:
    """Keep long names, supported values and unavailable roles visible offline."""
    links = "".join(
        f'<li><a href="plate-tables/{p.panel_id}.html">{escape(p.title)} — source unit {escape(p.unit)}, depth unit {escape(p.depth_unit)}; page {p.rows[0]["page"]}</a></li>'
        for p in panels
    )
    return _document(
        records.name,
        f'<h1>{escape(records.name)}</h1><p>Private early observation plate: {escape(records.site_id)}; {records.sample_count} registered samples. A complete plate accounts for unavailable panels; it is not a fully measured or reconstructed site.</p><p>Native pollen channels are not approved cereal/open-land classes. Filled circles are positive recorded values, open circles are explicit zeros, and crosses below the axis are unreported values. No lines bridge missing observations. Source age claims remain unselected; approved age, regional cover, local cover and recent contrast are unavailable unless their own scientific producer is admitted.</p><nav><a href="plates.pdf">Printable vector PDF</a> · <a href="plates.svg">Complete vector SVG</a> · <a href="figure-data.csv">Exact figure rows</a> · <a href="index.html">Source dossier</a></nav><h2>Accessible panel tables</h2><p>Every data mark links to its row below. No hover or colour is required. Source age claims, missing chronology, and unavailable fits stay distinct; public export is not authorized by this private account.</p><ul>'
        + links
        + "</ul>",
    )
