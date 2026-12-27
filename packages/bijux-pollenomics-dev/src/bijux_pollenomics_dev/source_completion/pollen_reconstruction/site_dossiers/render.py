"""Render a private site dossier without extending source-use scope."""

from __future__ import annotations

import html
from typing import Any


def dossier_html(dossier: dict[str, Any]) -> bytes:
    """Expose support and explicit next evidence alongside owned source peers."""

    def esc(value: Any) -> str:
        return html.escape(str(value), quote=True)

    timeline = []
    for row in dossier["dataset_timeline"]:
        timeline.append(
            "<tr>"
            + "".join(
                f"<td>{esc(row[key] if row[key] is not None else 'unavailable')}</td>"
                for key in (
                    "dataset_id",
                    "collection_unit_id",
                    "registered_samples",
                    "count_source_status",
                    "retained_screen_count_only_samples",
                    "retained_screen_age_claim_samples",
                    "historical_screen_candidates",
                    "historical_screen_excluded",
                    "comparison_eligibility",
                    "next_evidence",
                )
            )
            + "</tr>"
        )
    context = []
    for row in dossier["published_model_contexts"]:
        context.append(
            "<li>"
            + esc(row["dataset_id"])
            + "; native chronology "
            + esc(row["chronology_id"])
            + "; declared published grids "
            + esc(row["declared_grid_ids"])
            + "; geometry candidates "
            + esc(row["original_geometry_candidates"])
            + "; conditional source association, not independent validation.</li>"
        )
    endpoint = dossier.get("historical_endpoint")
    endpoint_witnesses = [
        row
        for row in dossier["historical_source_witnesses"]
        if row.get("window") in (0, 1)
    ]
    product_rows = [
        "<tr>"
        + "".join(
            f"<td>{esc(row.get(key) if row.get(key) is not None else 'unavailable')}</td>"
            for key in ("role", "status", "support_samples", "link", "next_action")
        )
        + "</tr>"
        for row in dossier["planned_products"]
    ]
    witness_rows = [
        "<tr>"
        + "".join(
            f"<td>{esc(row.get(key) if row.get(key) is not None else 'unavailable')}</td>"
            for key in (
                "sample_id",
                "dataset_id",
                "collection_unit_id",
                "chronology_id",
                "window",
                "observation_id",
                "historical_lookup",
                "historical_count",
                "historical_status",
            )
        )
        + "</tr>"
        for row in endpoint_witnesses
    ]
    source_links = (
        '<p><a href="observations.csv">Source observations</a>; <a href="observed.svg">native-depth profile</a>; <a href="event-strips.svg">source-window support</a>.</p>'
        if dossier["observed_profile"] is not None
        else "<p>No source profile is available for this registered parent.</p>"
    )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        f"<title>Source dossier {esc(dossier['site_id'])}</title>"
        f"<h1>{esc(dossier['name'] or dossier['site_id'])}</h1>"
        f"<p>Native identity {esc(dossier['site_id'])}; country {esc(dossier['country_code'])} "
        f"({esc(dossier['country_status'])}); physical grouping {esc(dossier['physical_identity'])}.</p>"
        f"<p>Registered samples: {dossier['registered_samples']}; native collection units: "
        f'{esc(dossier["collection_unit_ids"])}. <a href="dossier.json">Complete source record</a>.</p>'
        "<h2>Source and chronology timeline</h2><p>Historical screen candidates and source age claims are not approved chronologies or comparison eligibility. "
        "Unavailable values are not zero observations. Scientific refusal, denied source use and pending review remain separate.</p>"
        "<table><thead><tr><th>Dataset</th><th>Unit</th><th>Samples</th><th>Count use</th><th>Count only under retained age screen</th><th>Retained age-screen claim</th><th>Historical candidates</th><th>Historical exclusions</th><th>Comparison status</th><th>Next evidence</th></tr></thead><tbody>"
        + "".join(timeline)
        + "</tbody></table><h2>Source observations and endpoints</h2>"
        + (
            f"<p>Historical source endpoint account: {esc(endpoint)}</p>"
            if endpoint
            else "<p>Historical endpoint account unavailable for this registered site.</p>"
        )
        + "<p>These source-model witnesses use an unreviewed historical lookup; they do not establish approved taxonomy or chronology. Window 0 is the younger and window 1 the older source endpoint.</p>"
        + "<table><thead><tr><th>Sample</th><th>Dataset</th><th>Unit</th><th>Source chronology</th><th>Window</th><th>Native observation</th><th>Historical lookup</th><th>Source count</th><th>Status</th></tr></thead><tbody>"
        + "".join(witness_rows)
        + "</tbody></table>"
        + source_links
        + "<h2>Planned products</h2><table><thead><tr><th>Role</th><th>Status</th><th>Sample support</th><th>Peer</th><th>Next action</th></tr></thead><tbody>"
        + "".join(product_rows)
        + "</tbody></table>"
        + "<h2>Published model context</h2><ul>"
        + (
            "".join(context)
            if context
            else "<li>No source-matched published model context established.</li>"
        )
        + "</ul><p>Published source-record lineage: "
        + esc(dossier["published_source_lineage"] or "unavailable")
        + ". Source-record coordinate distance is not a distance to the grid centre. Spatial overlap, shared period, data ancestry and eligibility require source-matched evidence. Numerical subtraction is refused while definitions are not shown comparable.</p>"
        + "<p>Source atlas candidates: "
        + esc(dossier["published_atlas_candidates"] or "none matched")
        + f'. Name-only candidates do not establish identity. <a href="https://github.com/bijux/bijux-pollenomics/blob/{esc(dossier["repository_revision"])}/reports/science/swedish-landscape-history/atlas/README.md">Open the separate published source atlas</a>.</p>'
        + "<p>Regional, local and change reconstructions remain pending or explicitly unavailable; a source record is not a fitted result. All pages are private and require the source-use conditions in the manifest.</p>"
        + '<p><a href="../../index.html">All registered sites</a></p></html>\n'
    ).encode("utf-8")
