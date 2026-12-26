"""Build the source-bound grid and site evidence displayed by the atlas."""

from __future__ import annotations

import json
from typing import Any

from .atlas_captions import captions


def payload(frames: dict[str, Any], geometry: dict[str, Any]) -> dict[str, Any]:
    """Keep modeled grid values, metadata points and frozen headline distinct."""
    grids = geometry["grids"]["features"]
    sites = geometry["sites"]["features"]
    if not grids or not sites:
        raise ValueError("Atlas requires represented source grids and metadata sites")
    periods = [
        {"younger_bp": row["younger_bp"], "older_bp": row["older_bp"]}
        for row in grids[0]["properties"]["windows"]
    ]
    if len(periods) != len({(row["younger_bp"], row["older_bp"]) for row in periods}):
        raise ValueError("Grid window axis contains duplicate periods")
    for grid in grids:
        actual = [
            {"younger_bp": row["younger_bp"], "older_bp": row["older_bp"]}
            for row in grid["properties"]["windows"]
        ]
        if actual != periods:
            raise ValueError("Grid window axes do not match")
    holdout = captions(frames)["holdout"]
    pollen = {
        key: {
            "positive": sum(
                1
                for row in frames["pollen"]
                if row["point_window"] == key and row["status"] == "positive"
            ),
            "unreported": sum(
                1
                for row in frames["pollen"]
                if row["point_window"] == key and row["status"] == "unreported"
            ),
        }
        for key in ("younger", "older")
    }
    return {
        "schema": "swedish-landscape-atlas.v1",
        "windows": periods,
        "grids": geometry["grids"],
        "sites": geometry["sites"],
        "pollen": pollen,
        "review_cohorts": {
            "fixed_recent": captions(frames)["landscape"],
            "both_high": captions(frames, "both_high")["landscape"],
        },
        "headline": (
            f"Retained prediction holdout: {holdout['site_count']} sites, "
            f"{holdout['sample_count']} samples, "
            f"{holdout['scored_site_bins']} of {holdout['attempted_site_bins']} "
            "site-bins scored."
        ),
    }


def script_bytes(document: dict[str, Any]) -> bytes:
    """Serialize the payload safely as a local file-protocol script."""
    encoded = json.dumps(document, ensure_ascii=True, sort_keys=True, allow_nan=False)
    return f"window.SWEDISH_ATLAS = {encoded};\n".encode()
