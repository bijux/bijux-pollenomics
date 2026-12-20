"""Keep published Dags Mosse laboratory assays separate from Neotoma controls."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

SNAPSHOT_SHA = "dbaa23a3d1db9a3cdeda52c68573fd90e5f7054996fb732e6b3b21975a4564eb"
ASSAYS = (
    ("Lu-2106", 7010, 70, 505.0),
    ("Lu-2107", 7000, 70, 495.0),
    ("Lu-2108", 6970, 70, 447.5),
)


def candidates(
    controls: list[dict[str, Any]], lab: str, age: int, error: int
) -> dict[str, Any]:
    """Separate literal lab-ID matches from numeric age/error coincidences."""
    ids = []
    values = []
    for control in controls:
        geochron = control.get("geochron") or {}
        if geochron.get("labnumber") == lab:
            ids.append(control["chroncontrolid"])
        if (
            geochron.get("agetype") == "Radiocarbon years BP"
            and geochron.get("geochronage") == age
            and geochron.get("geochronerroryounger") == error
            and geochron.get("geochronerrorolder") == error
        ):
            values.append(
                {
                    "control_id": control["chroncontrolid"],
                    "depth_cm": control.get("depth"),
                }
            )
    return {"lab_id_matches": ids, "raw_age_error_candidates": values}


def inspect(snapshot: Path) -> dict[str, Any]:
    """Read a pinned historical snapshot; no calibration or depth mapping is inferred."""
    raw = snapshot.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SNAPSHOT_SHA:
        raise ValueError("Neotoma snapshot identity differs")
    data = json.loads(raw)
    if data.get("generated_on") != "2026-04-01" or data.get("source") != "Neotoma":
        raise ValueError("Neotoma snapshot provenance differs")
    rows = [
        row["site"]
        for row in data["rows"]
        if row["site"]["dataset"]["datasetid"] == 4011
    ]
    if len(rows) != 1:
        raise ValueError("Dags Mosse dataset identity is not unique")
    site = rows[0]
    unit = site["collectionunit"]
    if (site["siteid"], unit["collectionunitid"], unit["defaultchronology"]) != (
        3077,
        3884,
        30604,
    ):
        raise ValueError("Dags Mosse collection identity differs")
    chronologies = {
        row["chronology"]["chronologyid"]: row["chronology"]
        for row in unit["chronologies"]
    }
    if len(chronologies) != len(unit["chronologies"]) or set(chronologies) != {
        30604,
        30605,
    }:
        raise ValueError("Dags Mosse chronology identity differs")
    reference = chronologies[30604]
    reference_controls = reference["chroncontrols"]
    if (
        reference["chronology"]["modelagetype"] != "Radiocarbon years BP"
        or len(reference_controls) != 3
        or len({row["chroncontrolid"] for row in reference_controls}) != 3
    ):
        raise ValueError("Referenced chronology control population differs")
    selected = chronologies[30605]
    controls = selected["chroncontrols"]
    if (
        selected["chronology"]["modelagetype"] != "Calibrated radiocarbon years BP"
        or len(controls) != 21
        or len({row["chroncontrolid"] for row in controls}) != len(controls)
    ):
        raise ValueError("MADCAP control population differs")
    result = {
        "dataset_id": 4011,
        "unit_default_reference": 30604,
        "compared_chronology": 30605,
        "default_flags": {
            key: row["chronology"]["isdefault"] for key, row in chronologies.items()
        },
        "reference_control_count": len(reference_controls),
        "reference_controls": {
            "control_types": [row["chroncontroltype"] for row in reference_controls],
            "null_lab_numbers": sum(
                (row.get("geochron") or {}).get("labnumber") is None
                for row in reference_controls
            ),
            "null_geochron_ages": sum(
                (row.get("geochron") or {}).get("geochronage") is None
                for row in reference_controls
            ),
            "assays": {
                lab: candidates(reference_controls, lab, age, error)
                for lab, age, error, _ in ASSAYS
            },
        },
        "control_count": len(controls),
        "null_lab_numbers": sum(
            (row.get("geochron") or {}).get("labnumber") is None for row in controls
        ),
        "assays": {
            lab: candidates(controls, lab, age, error) for lab, age, error, _ in ASSAYS
        },
    }
    if hashlib.sha256(snapshot.read_bytes()).hexdigest() != SNAPSHOT_SHA:
        raise ValueError("Neotoma snapshot changed during reading")
    return result
