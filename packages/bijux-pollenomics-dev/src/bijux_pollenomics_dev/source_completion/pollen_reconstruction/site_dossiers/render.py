"""Render a private site dossier without extending source-use scope."""

from __future__ import annotations

import html
from typing import Any


def _text(value: Any) -> str:
    return html.escape("Unavailable" if value is None else str(value), quote=True)


def _status(value: Any) -> str:
    return _text(value).replace("_", " ")


def _items(values: list[Any]) -> str:
    if not values:
        return "Unavailable"
    return "<ul>" + "".join(f"<li>{_text(value)}</li>" for value in values) + "</ul>"


def _table(headings: tuple[str, ...], rows: list[list[str]]) -> str:
    if not rows:
        return "<p>No source records are available for this section.</p>"
    head = "".join(f'<th scope="col">{_text(value)}</th>' for value in headings)
    body = "".join(
        "<tr>" + "".join(f"<td>{value}</td>" for value in row) + "</tr>" for row in rows
    )
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def dossier_html(dossier: dict[str, Any]) -> bytes:
    """Expose support and explicit next evidence alongside owned source peers."""
    timeline = []
    for row in dossier["dataset_timeline"]:
        support = (
            f"Registered: {_text(row['registered_samples'])}<br>"
            f"Count candidates: {_text(row['count_candidate_samples'])}<br>"
            f"Count only under retained age screen: {_text(row['retained_screen_count_only_samples'])}<br>"
            f"Retained age-screen claims: {_text(row['retained_screen_age_claim_samples'])}<br>"
            f"Historical candidates / exclusions: {_text(row['historical_screen_candidates'])} / {_text(row['historical_screen_excluded'])}"
        )
        rights = (
            f"Counts: {_status(row['count_source_status'])}<br>"
            f"Chronology: {_status(row['chronology_source_status'])}"
        )
        if row["count_source_reasons"]:
            rights += _items(row["count_source_reasons"])
        if row["chronology_source_reason"]:
            rights += f"<br>{_status(row['chronology_source_reason'])}"
        timeline.append(
            [
                f"{_text(row['dataset_id'])}<br>{_text(row['collection_unit_id'])}",
                support,
                rights,
                _status(row["comparison_eligibility"]),
                _items(row["next_evidence"]),
            ]
        )
    witnesses = []
    for row in dossier["historical_source_witnesses"]:
        if row.get("window") not in (0, 1):
            continue
        witnesses.append(
            [
                _text(row.get("sample_id")),
                f"{_text(row.get('dataset_id'))}<br>{_text(row.get('collection_unit_id'))}",
                _text(row.get("chronology_id")),
                "Younger (0)" if row["window"] == 0 else "Older (1)",
                _text(row.get("observation_id")),
                f"{_text(row.get('historical_lookup'))}<br>Count: {_text(row.get('historical_count'))}",
                _status(row.get("historical_status")),
            ]
        )
    older_positive = [
        row
        for row in dossier["historical_source_witnesses"]
        if row.get("window") == 1 and row.get("positive_direct_witness") is True
    ]
    if older_positive:
        example = older_positive[0]
        older_summary = (
            f"<p>Older-window source-positive occurrence: {_text(example['sample_id'])}, "
            f"{_text(example['dataset_id'])}, {_text(example['chronology_id'])}; "
            f"historical label {_text(example['historical_lookup'])}, count {_text(example['historical_count'])}. "
            "This is a source witness, not an approved taxon or a young observation.</p>"
        )
    else:
        older_summary = "<p>No older-window positive occurrence is shown in this source account; unavailable evidence is not a zero.</p>"
    products = []
    for row in dossier["planned_products"]:
        link = (
            '<a href="observed.svg">Depth profile</a>'
            if row["link"] == "observed.svg"
            else "Unavailable"
        )
        products.append(
            [
                _text(row["role"]),
                _status(row["status"]),
                _text(row["support_samples"]),
                link,
                _text(row["next_action"]),
            ]
        )
    contexts = []
    for row in dossier["published_model_contexts"]:
        candidates = [
            f"{item.get('metadata_site_name') or 'Unnamed'}: radius {item.get('metadata_radius_m') if item.get('metadata_radius_m') is not None else 'unavailable'} m; identity not authenticated"
            for item in row["original_geometry_candidates"]
        ]
        contexts.append(
            [
                f"{_text(row['dataset_id'])}<br>{_text(row['collection_unit_id'])}",
                _text(row["chronology_id"]),
                _text(", ".join(map(str, row["declared_grid_ids"])) or None),
                _text(", ".join(map(str, row["literal_panel"])) or None),
                _items(candidates),
            ]
        )
    lineage = [
        [
            _text(row["landclim_record_id"]),
            _text(row["landclim_grid_record_id"]),
            _text(row["source_record_coordinate_distance_km"]),
            _status(row["conclusion"]),
        ]
        for row in dossier["published_source_lineage"]
    ]
    atlas = [
        [
            _text(row["source_record_id"]),
            _text(row["source_name"]),
            _text(row["source_grid_label"]),
            _status(row["identity_status"]),
            _status(row["cross_provider_link"]),
        ]
        for row in dossier["published_atlas_candidates"]
    ]
    endpoint = dossier.get("historical_endpoint")
    endpoint_summary = (
        f"Source endpoint pattern: {_status(endpoint['pattern'])}; same-profile pairs: {_text(endpoint['profile_pair_count'])}."
        if endpoint
        else "No historical endpoint account is available for this site."
    )
    source_links = (
        '<p><a href="observations.csv">Source observations</a> · <a href="observed.svg">Native-depth profile</a> · <a href="event-strips.svg">Source-window support</a></p>'
        if dossier["observed_profile"] is not None
        else "<p>No source profile is available for this registered parent.</p>"
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>Source dossier {_text(dossier['site_id'])}</title>"
        "<style>body{font:16px/1.5 system-ui,sans-serif;color:#17243b;max-width:88rem;margin:auto;padding:1rem 1.5rem}h1,h2{line-height:1.2}section{margin:2rem 0}.table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:52rem}th,td{text-align:left;vertical-align:top;border-bottom:1px solid #d7dfe5;padding:.6rem;overflow-wrap:anywhere}th{background:#eef3f7}td ul{margin:.1rem 0;padding-left:1.2rem}.notice{background:#eef3f7;padding:1rem;border-left:4px solid #52677e}a{color:#005a8d}</style></head><body>"
        f"<h1>{_text(dossier['name'] or dossier['site_id'])}</h1>"
        f"<p>Native identity: {_text(dossier['site_id'])} · Country: {_text(dossier['country_code'])} ({_status(dossier['country_status'])}) · Physical grouping: {_status(dossier['physical_identity'])}.</p>"
        f'<p>Registered samples: {_text(dossier["registered_samples"])} · Collection units: {_text(", ".join(dossier["collection_unit_ids"]) or None)} · <a href="dossier.json">Complete source record (JSON)</a></p>'
        '<p class="notice">Private source account. A source age or historical screen is not an approved chronology, and an unavailable value is not a zero observation.</p>'
        "<section><h2>Source and chronology timeline</h2>"
        + _table(
            (
                "Dataset and unit",
                "Sample support",
                "Source use",
                "Comparison status",
                "Next evidence",
            ),
            timeline,
        )
        + "</section><section><h2>Source observations and endpoints</h2>"
        + f"<p>{endpoint_summary}</p>"
        + "<p>These witnesses use an unreviewed historical lookup; they do not establish approved taxonomy or chronology.</p>"
        + older_summary
        + f"<details><summary>View all {len(witnesses)} endpoint witness rows</summary>"
        + _table(
            (
                "Sample",
                "Dataset and unit",
                "Source chronology",
                "Window",
                "Native observation",
                "Historical lookup",
                "Status",
            ),
            witnesses,
        )
        + "</details>"
        + source_links
        + "</section><section><h2>Planned products</h2>"
        + _table(("Role", "Status", "Sample support", "Peer", "Next action"), products)
        + "</section><section><h2>Published model context</h2>"
        + "<p>These are conditional source associations, not independent validation.</p>"
        + _table(
            (
                "Dataset and unit",
                "Source chronology",
                "Declared grids",
                "Literal panel",
                "Geometry candidates",
            ),
            contexts,
        )
        + "<h3>Published source-record lineage</h3><p>The distance below is between source metadata records, not from the site to a grid centre.</p>"
        + _table(
            (
                "Source record",
                "Published grid",
                "Metadata distance (km)",
                "Identity qualification",
            ),
            lineage,
        )
        + "<h3>Source atlas candidates</h3><p>Name-only candidates do not establish identity.</p>"
        + _table(
            ("Source record", "Name", "Source grid", "Identity", "Cross-provider link"),
            atlas,
        )
        + f'<p><a href="https://github.com/bijux/bijux-pollenomics/blob/{_text(dossier["repository_revision"])}/reports/science/swedish-landscape-history/atlas/README.md">Open the separate published source atlas</a>.</p>'
        + "<p>Spatial overlap, shared period, data ancestry and eligibility require source-matched evidence. Numerical subtraction is refused while comparability is unestablished. Regional, local and change analyses remain pending or explicitly unavailable.</p></section>"
        + '<p><a href="../../index.html">All registered sites</a></p></body></html>\n'
    ).encode("utf-8")
