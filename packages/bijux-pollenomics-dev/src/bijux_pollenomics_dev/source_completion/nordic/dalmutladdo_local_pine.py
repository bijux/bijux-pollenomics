"""Relate reported Dalmutladdo pine stomata to conditional pollen windows."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from ..nordic_direct_pollen import _read_rows

RELATIONAL = Path("data/neotoma/relational")
SOURCE_REPORT = Path("reports/science/dalmutladdo-lra-input/report.json")
PANEL = Path(
    "docs/report/pollen-reconstruction/nordic-static-basin-scenarios/report.json"
)
PINS = {
    SOURCE_REPORT: "55734d1ac5b783d53c7b43730359e63fbad57be99921f0780bcbc2da43b6b0b8",
    PANEL: "50d2e11aa053f22afe8aeb2b0867c2ee3c00340ad002a6ece71c36aafdbbedfe",
    RELATIONAL
    / "manifest.json": "6f6777a40b67bd0704eb1a982f19e6d451cad0d6e4a41dfebf5e3f28be33105b",
}
DATASET = "neotoma:dataset:20034"
SITE = "neotoma:site:13388"
CORE = "neotoma:collection-unit:14989"
CHRONOLOGY = "neotoma:chronology:14989:11601"


def _load(path: Path, expected: str) -> Any:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"source identity differs: {path}")
    return json.loads(raw)


def select_window(age: int | float, windows: list[dict[str, Any]]) -> dict[str, Any]:
    """Require one point-age window; endpoints do not define age uncertainty."""
    if type(age) not in (int, float) or not math.isfinite(age):
        raise ValueError("point age is invalid")
    found = [
        row
        for row in windows
        if row["younger_cal_bp"] <= age < row["older_cal_bp_exclusive"]
    ]
    if len(found) != 1:
        raise ValueError("point age has ambiguous or absent window")
    return found[0]


def _positive_stomata(
    rows: list[dict[str, Any]], samples: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Select reported pine stomata while refusing ambiguous source ownership."""
    observations: dict[str, dict[str, Any]] = {}
    for row in rows:
        if (
            row.get("source_element") != "stomate"
            or row.get("source_reported_name") != "Pinus"
        ):
            continue
        sample_id = row["sample_id"]
        if (
            sample_id not in samples
            or sample_id in observations
            or row["site_id"] != SITE
            or row["dataset_id"] != DATASET
            or row["collection_unit_id"] != CORE
            or row["source_taxon_id"] != 385
            or row["source_element_type"] != "stomate"
            or row["source_unit"] != "NISP"
            or type(row["source_value"]) is not int
            or row["source_value"] <= 0
        ):
            raise ValueError("pine stomata observation is invalid or ambiguous")
        observations[sample_id] = row
    if not observations:
        raise ValueError("no positive pine stomata observations")
    return observations


def compare(repository: Path) -> dict[str, Any]:
    """Read governed Neotoma records, keeping missing observations unresolved."""
    repository = repository.resolve(strict=True)
    source = _load(repository / SOURCE_REPORT, PINS[SOURCE_REPORT])
    panel = _load(repository / PANEL, PINS[PANEL])
    manifest = _load(
        repository / RELATIONAL / "manifest.json", PINS[RELATIONAL / "manifest.json"]
    )
    if (
        source["dataset_id"] != DATASET
        or source["collection_unit_id"] != CORE
        or source["site_id"] != SITE
        or source["neotoma_source_samples"] != 72
    ):
        raise ValueError("governed Dalmutladdo source identity differs")
    cases = [
        case
        for case in panel["cases"]
        if case["case_id"] == "20034.metadata_static_radius"
    ]
    if len(cases) != 1:
        raise ValueError("conditional panel case differs")
    case = cases[0]
    if (
        case["native_dataset_id"] != 20034
        or case["native_collection_unit_id"] != 14989
        or case["accepted_samples"] != 72
        or case["selected_named_calibrated_chronology"]["chronology_id"] != 11601
        or case["parameter_taxa"] != ["Betula", "Pinus sylvestris", "Poaceae"]
    ):
        raise ValueError("conditional source, chronology or taxon panel differs")
    windows = case["results"]
    if len(windows) != case["occupied_windows"]:
        raise ValueError("conditional panel window roster differs")
    rows: dict[str, list[dict[str, Any]]] = {}
    checked: dict[Path, str] = dict(PINS)
    for surface in ("samples", "age_claims", "observations"):
        selected: list[dict[str, Any]] = []
        for part in manifest["surfaces"][surface]["parts"]:
            relative = RELATIONAL / part["path"]
            digest = part["sha256"]
            checked[relative] = digest
            selected.extend(
                row
                for row in _read_rows(repository / relative, expected_sha256=digest)
                if (
                    row.get("chronology_id") == CHRONOLOGY
                    if surface == "age_claims"
                    else row.get("dataset_id") == DATASET
                )
            )
        rows[surface] = selected
    samples: dict[str, dict[str, Any]] = {}
    for row in rows["samples"]:
        sample_id = row["sample_id"]
        if (
            sample_id in samples
            or row["site_id"] != SITE
            or row["collection_unit_id"] != CORE
        ):
            raise ValueError("source sample ownership differs")
        samples[sample_id] = row
    if len(samples) != 72:
        raise ValueError("source sample population differs")
    ages: dict[str, dict[str, Any]] = {}
    for row in rows["age_claims"]:
        sample_id = row["subject_id"]
        if sample_id not in samples:
            continue
        if sample_id in ages:
            raise ValueError("duplicate selected source age")
        ages[sample_id] = row
    if set(ages) != set(samples):
        raise ValueError("selected source ages are incomplete")
    observations = _positive_stomata(rows["observations"], samples)
    matches = []
    for sample_id, observation in sorted(observations.items()):
        age = ages[sample_id]["source_age_value"]
        window = select_window(age, windows)
        matches.append(
            {
                "sample_id": sample_id,
                "source_depth_cm": samples[sample_id]["source_depth"],
                "source_age_claim_id": ages[sample_id]["chronology_claim_id"],
                "point_cal_bp": age,
                "younger_cal_bp": ages[sample_id]["source_age_younger"],
                "older_cal_bp": ages[sample_id]["source_age_older"],
                "reported_stomata_count": observation["source_value"],
                "window_younger_cal_bp": window["younger_cal_bp"],
                "window_older_cal_bp_exclusive": window["older_cal_bp_exclusive"],
                "conditional_pinus_cover": window["conditional_cover"][1],
            }
        )
    for path, digest in checked.items():
        if hashlib.sha256((repository / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"source identity changed during comparison: {path}")
    return {
        "schema_version": "dalmutladdo-local-pine-correspondence.v1",
        "dataset_id": DATASET,
        "chronology_id": CHRONOLOGY,
        "matched_source_samples": len(samples),
        "positive_stomata_samples": len(matches),
        "samples_without_reported_positive_stomata": len(samples) - len(matches),
        "positive_stomata_by_point_window": dict(
            Counter(str(row["window_younger_cal_bp"]) for row in matches)
        ),
        "source_report_sha256": PINS[SOURCE_REPORT],
        "conditional_panel_sha256": PINS[PANEL],
        "neotoma_manifest_sha256": PINS[RELATIONAL / "manifest.json"],
        "matches": matches,
        "limits": "Reported positive stomata are not absence controls, a first arrival date, a regional cover measurement, or independent verification of modeled vegetation. Point-age windows do not propagate joint age uncertainty.",
    }


def main() -> None:
    """Print the source-bound point-age comparison as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.repository), indent=2))


if __name__ == "__main__":
    main()
