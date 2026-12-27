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
    points: list[tuple[float, float, str, str, str]] = []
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
                points.append(
                    (
                        depth,
                        age,
                        age_type,
                        str(row["sample_id"]),
                        str(row.get("reviewed_depth_scope", "not_assessed")),
                    )
                )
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
            svg.append(
                '<text x="145" y="510" font-size="12">Hollow red: outside the caller-reviewed depth range; all points remain unselected.</text>'
            )
            for depth, age, _kind, sample, scope in points:
                x = _position(age, amin, amax, 145, 690)
                y = _position(depth, ymin, ymax, 110, 325)
                style = (
                    'fill="white" stroke="#b22626" stroke-width="2"'
                    if scope == "outside_reviewed_source_range"
                    else 'fill="#285a79"'
                )
                svg.append(
                    f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" {style}><title>{escape(sample)}: source age {age:.6g}, source depth {depth:.6g}; {escape(scope)}</title></circle>'
                )
    svg.append("</svg>")
    return ("\n".join(svg) + "\n").encode("utf-8")


def index_html(
    records: Mapping[str, Any], period_rows: Sequence[Mapping[str, Any]] = ()
) -> bytes:
    """Render a private, navigable source-review index with explicit limits."""
    sites = records["sites"]
    partition = records["screen_partition"]
    summary = records["screen_summary"]
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        "<title>Whole-site chronology recovery review</title>",
        "<style>body{font:16px system-ui;max-width:76rem;margin:2rem auto;padding:0 1rem;line-height:1.5}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #ccc;padding:.5rem;text-align:left;vertical-align:top}th{background:#eef3f5}.scroll{overflow-x:auto}</style></head><body>",
        "<h1>Whole-site chronology recovery review</h1>",
        "<p>Private source evidence only. No scientific chronology has been selected; source ages, varves and radiocarbon-scale values are not automatically calibrated dates. Missing labels are not measured zeros and no original pollen denominator is asserted.</p>",
        f"<p>Historical screen: {summary['sites_before']} sites and {summary['samples_before']} samples before the screen; {summary['candidate_sites']} sites and {len(partition['candidates'])} candidate samples after it. The {len(partition['whole_site_exclusions'])} wholly excluded samples belong to {summary['whole_loss_sites']} sites; {len(partition['partial_site_exclusions'])} further exclusions belong to {summary['partial_loss_sites']} partially retained sites. These are not selected dates.</p>",
        f"<p>No new chronology decision was supplied: zero newly dated samples, zero ambiguous admissible calendar assignments, and {len(partition['whole_site_exclusions'])} source-review samples unresolved. This does not mean source evidence is unambiguous. The historical screen remains unchanged; source-use refusals and unresolved external evidence remain explicit.</p>",
        '<p><a href="whole-site-recovery.csv">Site recovery table</a> · <a href="period-gains.csv">Period gains</a> · <a href="sample-evidence.csv">Sample evidence</a> · <a href="source-label-observations.csv">Literal source-label matches</a> · <a href="review.json">Source review data</a> · <a href="manifest.json">Manifest</a></p>',
        '<div class="scroll"><table><thead><tr><th>Source site</th><th>Samples</th><th>Literal label matches</th><th>Source review</th><th>Age-depth panel</th></tr></thead><tbody>',
    ]
    for site in sites:
        identity = str(site["site_id"])
        suffix = identity.removeprefix("neotoma:site:")
        names = " / ".join(site["source_site_names"]) or identity
        count = site["source_label_match_count"]
        label = "unavailable" if count is None else str(count)
        notes = []
        for entry in site["source_search"]:
            note = escape(entry["search_review"])
            url = entry.get("candidate_url")
            notes.append(
                f'{note} <a href="{escape(url, quote=True)}">Source metadata</a>'
                if url
                else note
            )
        if site["source_search_withheld"]:
            notes.append("Some metadata use is unavailable.")
        scope_counts = site.get("reviewed_depth_scope_counts", {})
        inside = scope_counts.get("inside_reviewed_source_range", 0)
        outside = scope_counts.get("outside_reviewed_source_range", 0)
        unknown = scope_counts.get(
            "authorized_cm_depth_unavailable", 0
        ) + scope_counts.get("source_note_unavailable_or_changed", 0)
        total_scope = inside + outside + unknown
        if total_scope:
            heading = (
                "Caller-reviewed source range; "
                if inside + outside
                else "Source model range unavailable; "
            )
            notes.append(
                f"{heading}{inside} inside, {outside} outside, {unknown} unassessed "
                f"of {total_scope} applicable samples. "
                "Inside the reviewed range is not an accepted chronology; zero levels have an approved calendar placement."
            )
        repeated = sum(
            len(items)
            for items in site.get(
                "source_nonunique_reported_control_depths", {}
            ).values()
        )
        if repeated:
            notes.append(
                f"{repeated} reported control depth(s) have multiple source controls; precision and linkage remain unresolved."
            )
        parts.append(
            f'<tr><td>{escape(names)}<br><small>{escape(identity)}</small></td><td>{site["sample_count"]}</td><td>{label}</td><td>{"<br>".join(notes)}</td><td><a href="sites/{escape(suffix, quote=True)}/age-depth.svg">Source age-depth</a></td></tr>'
        )
    parts.append("</tbody></table></div>")
    if period_rows:
        parts.append(
            "<h2>Demonstrated gains by source period</h2><p>Zero newly moved sites and levels describe this review only, not historical absence or an upper bound on future recovery. All listed source sites remain calendar-unresolved. A site with any chronology refusal is counted once in the refusal group; all other sites are in the no-refusal group.</p>"
        )
        parts.append(
            '<div class="scroll"><table><thead><tr><th>Source period</th><th>New sites</th><th>New levels</th><th>Unresolved sites</th><th>Sites with any chronology refusal</th><th>Sites without chronology refusal</th><th>Unresolved levels</th></tr></thead><tbody>'
        )
        for row in period_rows:
            parts.append(
                f"<tr><td>{escape(str(row['period']))}</td><td>{row['newly_moved_sites']}</td><td>{row['newly_dated_levels']}</td><td>{row['unresolved_sites']}</td><td>{row['sites_with_any_chronology_refusal']}</td><td>{row['sites_without_chronology_refusal']}</td><td>{row['unresolved_levels']}</td></tr>"
            )
        parts.append("</tbody></table></div>")
    parts.append("</body></html>")
    return ("\n".join(parts) + "\n").encode("utf-8")
