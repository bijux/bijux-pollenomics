"""Read a bounded Bökesjön point-age example without claiming regional equivalence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .contrast_calendar import membership_boundaries

REQUEST = "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json"
REQUEST_SHA256 = "c5aea451438bda9f6dede0269fc1b03549702540cabeb6bc693908f2c791da8c"
RAW = "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
RAW_SHA256 = "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134"


def _read(root: Path, relative: str, expected: str) -> dict[str, Any]:
    path = root / relative
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Required point-age source is unavailable: {relative}")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"Point-age source identity differs: {relative}")
    value = json.loads(content)
    if not isinstance(value, dict):
        raise ValueError("Point-age source must be a JSON object")
    return value


def bokesjon_membership(root: Path) -> dict[str, Any]:
    """Reconcile the two published request samples with the native raw ages.

    This bounded point-age roster is not a grid-window reconstruction. Its
    missing chronology bounds and collection date remain explicitly unknown.
    """
    request = _read(root, REQUEST, REQUEST_SHA256)
    raw = _read(root, RAW, RAW_SHA256)
    entries = [
        entry
        for entry in request["evidence"]
        if entry.get("evidence_id") == "raw_snapshot"
    ]
    if (
        len(entries) != 1
        or entries[0].get("path") != RAW
        or entries[0].get("sha256") != RAW_SHA256
    ):
        raise ValueError("Point request and raw source identity differ")
    samples = request["regional"]["samples"]
    if len(samples) != 1:
        raise ValueError("Expected one point-age request")
    declared = samples[0]
    owner = declared["native_source"]
    if (
        declared.get("age_type") != "calibrated_bp"
        or declared.get("age_bounds_status") != "not_reported"
    ):
        raise ValueError("Point-age chronology declaration differs")
    if (
        declared["site_id"],
        owner["collection_unit_id"],
        owner["dataset_id"],
        owner["chronology_id"],
    ) != ("28872", 39241, 54001, 38422):
        raise ValueError("Point-age source owner differs")
    pairs = list(zip(owner["sample_ids"], declared["age_points_bp"], strict=True))
    if len(pairs) != 2 or len({sample for sample, _ in pairs}) != 2:
        raise ValueError("Point-age sample ownership is ambiguous")
    sites = [
        item["site"] for item in raw["rows"] if item["site"].get("siteid") == 28872
    ]
    if len(sites) != 1:
        raise ValueError("Point-age site identity is ambiguous")
    unit = sites[0]["collectionunit"]
    if (
        unit.get("collectionunitid") != 39241
        or unit["dataset"].get("datasetid") != 54001
        or unit.get("colldate") is not None
    ):
        raise ValueError("Point-age collection metadata differs")
    native = unit["dataset"]["samples"]
    roster: dict[str, int] = {}
    for sample_id, age in pairs:
        matching = [entry for entry in native if entry.get("sampleid") == sample_id]
        if len(matching) != 1:
            raise ValueError("Point-age sample is missing or repeated")
        chronologies = [
            entry for entry in matching[0]["ages"] if entry.get("chronologyid") == 38422
        ]
        if len(chronologies) != 1:
            raise ValueError("Point-age chronology is missing or repeated")
        source = chronologies[0]
        if (
            type(age) is not int
            or source.get("age") != age
            or source.get("ageolder") is not None
            or source.get("ageyounger") is not None
            or source.get("agetype") != "Calibrated radiocarbon years BP"
            or source.get("chronologyname") != "LANDCLIM"
        ):
            raise ValueError("Point-age value or uncertainty differs")
        roster[f"neotoma:54001:{sample_id}:38422"] = age
    for path, expected in ((REQUEST, REQUEST_SHA256), (RAW, RAW_SHA256)):
        _read(root, path, expected)
    return {
        "request": REQUEST,
        "request_sha256": REQUEST_SHA256,
        "raw_source": RAW,
        "raw_sha256": RAW_SHA256,
        "site_id": "28872",
        "collection_unit_id": 39241,
        "dataset_id": 54001,
        "chronology_id": 38422,
        "collection_date": None,
        "age_bounds": "not_reported",
        "unit": "calibrated years BP",
        "roster": roster,
        "width_years": 100,
        "endpoint_events": membership_boundaries(roster, 100),
        "scope": "Two source-qualified point ages; not the LandClim grid-window input roster.",
    }
