"""Inspect retained BUS chronology controls without inventing transfer ties."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from typing import Any

SOURCES = {
    "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json": "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134",
    "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-53995.json": "7ff0ce9286983ab726e6fb9bcd95df3cf393ef0df7efde81a79b78d2c3fd92e5",
    "docs/report/countries/sweden/observed-pollen-trajectory/report.json": "7e178e4e45434e5f63720be3b118010d37ae3088f616282fa97ae49c37f45f6b",
}


def inspect(repository: Path) -> dict[str, Any]:
    """Read the exact retained source and comparison input bytes."""
    payloads = {}
    for name, expected in SOURCES.items():
        raw = (repository / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"Source identity differs: {name}")
        payloads[name] = json.loads(raw)
    source = payloads["data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"]
    prepared_name = "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-53995.json"
    prepared = payloads[prepared_name]
    report = payloads[
        "docs/report/countries/sweden/observed-pollen-trajectory/report.json"
    ]
    if source.get("source") != "Neotoma" or source.get("generated_on") != "2026-04-01":
        raise ValueError("Neotoma source generation differs")
    selected = [
        r["site"] for r in source["rows"] if r["site"]["dataset"]["datasetid"] == 53995
    ]
    if len(selected) != 1 or selected[0]["siteid"] != 28869:
        raise ValueError("BUS source identity differs")
    unit = selected[0]["collectionunit"]
    if unit["collectionunitid"] != 39238 or unit["handle"] != "BUS":
        raise ValueError("BUS collection owner differs")
    found = [
        r["chronology"]
        for r in unit["chronologies"]
        if r["chronology"]["chronologyid"] == 38418
    ]
    if len(found) != 1:
        raise ValueError("BUS chronology identity differs")
    chronology = found[0]
    metadata = chronology["chronology"]
    if (
        metadata["chronologyname"] != "LANDCLIM"
        or metadata["modelagetype"] != "Calibrated radiocarbon years BP"
    ):
        raise ValueError("BUS chronology semantics differ")
    if (prepared["dataset_id"], prepared["site_id"], prepared["chronology_id"]) != (
        "53995",
        "28869",
        "38418",
    ):
        raise ValueError("Prepared BUS source identity differs")
    if prepared["sample_age_bounds_present"] is not False:
        raise ValueError("Prepared BUS age-bound status differs")
    refs = [r for r in report["inputs"] if r["path"] == prepared_name]
    if len(refs) != 1 or refs[0]["sha256"] != SOURCES[prepared_name]:
        raise ValueError("Fixed trajectory input identity differs")
    controls = []
    for control in chronology["chroncontrols"]:
        geo = control.get("geochron") or {}
        controls.append(
            {
                "id": control["chroncontrolid"],
                "kind": control["chroncontroltype"],
                "source_depth": control["depth"],
                "source_thickness": control["thickness"],
                "age": control["chroncontrolage"],
                "younger": control["agelimityounger"],
                "older": control["agelimitolder"],
                "lab_id": geo.get("labnumber"),
                "raw_geochron_age": geo.get("geochronage"),
            }
        )
    if len({r["id"] for r in controls}) != len(controls):
        raise ValueError("Duplicate chronology control identity")
    return {
        "sources_sha256": SOURCES,
        "dataset_id": 53995,
        "site_id": 28869,
        "collection_unit_id": 39238,
        "chronology_id": 38418,
        "chronology": metadata,
        "controls": controls,
        "control_types": dict(Counter(row["kind"] for row in controls)),
        "prepared_sample_age_bounds_present": prepared["sample_age_bounds_present"],
        "per_control_donor_proxy_correspondence": "not_established",
        "withheld_tie_comparison": "not_evaluated_source_model_not_identifiable",
    }


def main() -> None:
    """Emit the represented chronology evidence, not a revised age model."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    print(
        json.dumps(
            inspect(parser.parse_args().repository), indent=2, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
