"""Render the retained Swedish holdout and landscape review panels."""

from __future__ import annotations

from decimal import Decimal
import html
import json
from typing import Any

from .atlas_captions import captions


def caption_document(frames: dict[str, Any]) -> dict[str, Any]:
    """Bind the displayed values to the exact admitted input identities."""
    return {
        "schema_version": "swedish-atlas-review-captions.v1",
        "source_sha256": frames["sources"],
        "panels": captions(frames),
        "high_quality_landscape": captions(frames, "both_high")["landscape"],
        "evidence_boundary": (
            "Three-site pollen prediction is not a local LOVE reconstruction; "
            "published grid values are modeled whole-cell cover, not independent "
            "vegetation observations or Swedish land-area totals."
        ),
    }


def caption_bytes(document: dict[str, Any]) -> bytes:
    """Serialize the caption record deterministically without nonfinite values."""
    return (
        json.dumps(
            document, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
        )
        + "\n"
    ).encode("utf-8")


def figure_bytes(document: dict[str, Any], cohort: str = "fixed_recent") -> bytes:
    """Provide a text-readable SVG with explicit missing and directional labels."""
    panels = document["panels"]
    holdout = panels["holdout"]
    if cohort not in {"fixed_recent", "both_high"}:
        raise ValueError("Unsupported review cohort")
    landscape = (
        panels["landscape"]
        if cohort == "fixed_recent"
        else document["high_quality_landscape"]
    )
    bands = landscape["bands"]
    cohort_label = (
        "Fixed recent cells"
        if cohort == "fixed_recent"
        else "Both endpoints high quality"
    )
    missing_count = sum(band["status"] == "unavailable" for band in bands)
    increase_count = sum(
        band["open_land_change_pp"] is not None
        and Decimal(band["open_land_change_pp"]) > 0
        for band in bands
    )
    text = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 440" role="img" aria-labelledby="title description">',
        '<title id="title">Swedish pollen holdout and modeled grid change</title>',
        f'<desc id="description">The holdout has {holdout["site_count"]} sites and '
        f"{holdout['sample_count']} samples; {holdout['scored_site_bins']} of "
        f"{holdout['attempted_site_bins']} site-bins were scored and "
        f"{holdout['refused_site_bins']} refused. "
        "Five matched latitude bands report open-land and cereal change; "
        f"Unavailable bands: {missing_count}; bands showing an increase: {increase_count}. "
        "Source and calculation details are in the adjacent caption record.</desc>",
        '<rect width="960" height="440" fill="white"/>',
        '<g fill="#172b39" font-family="sans-serif">',
        '<text x="30" y="38" font-size="22" font-weight="bold">Observed-pollen holdout</text>',
        f'<text x="30" y="76" font-size="19">{holdout["site_count"]} sites · {holdout["sample_count"]} samples</text>',
        f'<text x="30" y="110" font-size="19">{holdout["scored_site_bins"]} / {holdout["attempted_site_bins"]} scored site-bins</text>',
        f'<text x="30" y="144" font-size="17">{holdout["refused_site_bins"]} refused · {holdout["unscored_site_bins"]} otherwise unscored</text>',
        '<text x="30" y="180" font-size="15">Prior-exposed baseline, not a local LOVE result.</text>',
        '<text x="480" y="38" font-size="22" font-weight="bold">Modeled cover change</text>',
        '<text x="480" y="65" font-size="14">0–100 minus 100–350 BP · percentage points</text>',
        f'<text x="480" y="85" font-size="14">{cohort_label} · represented full-cell area</text>',
    ]
    for index, band in enumerate(bands):
        y = 120 + index * 44
        label = f"{band['south_latitude']}–{band['north_latitude']}°N"
        if band["status"] == "unavailable":
            detail = (
                "unavailable: no fixed-recent cohort"
                if cohort == "fixed_recent"
                else "unavailable: no both-high endpoint cohort"
            )
        else:
            ol = Decimal(band["open_land_change_pp"])
            cereal = Decimal(band["cereal_change_pp"])
            direction = "increase" if ol > 0 else "decrease" if ol < 0 else "zero"
            detail = (
                f"open land {ol:+.2f} ({direction}); cereals {cereal:+.2f}; "
                f"{band['grid_count']} cells"
            )
        text.append(
            f'<text x="480" y="{y}" font-size="15">'
            f"{html.escape(label)}: {html.escape(detail)}</text>"
        )
    text.extend(
        [
            '<text x="30" y="385" font-size="14">Modeled regional estimates are not local lake results or independent vegetation validation.</text>',
            '<text x="30" y="410" font-size="14">Source: Fyfe et al. (2021), PANGAEA 937075, CC BY 4.0; retained pollen holdout.</text>',
            "</g></svg>\n",
        ]
    )
    return "\n".join(text).encode("utf-8")
