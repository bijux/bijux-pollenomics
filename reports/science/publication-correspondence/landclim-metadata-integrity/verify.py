"""Check consistency of the recorded metadata result and governed products."""

from __future__ import annotations

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
REPORT = Path(__file__).with_name("result.json")
LOCK = ROOT / "reports/source-lock.json"
RESULT_PATH = (
    "reports/science/publication-correspondence/landclim-metadata-integrity/result.json"
)
PRODUCT = ROOT / "docs/report/publication-replay/landclim-study-inputs"
MEMBERS = {
    "manifest.json",
    "primary-source-crosswalk.csv",
    "records.jsonl",
    "refusals.csv",
    "report.json",
}


def main() -> None:
    result_bytes = REPORT.read_bytes()
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    if (
        lock.get("schema_version") != "research-report-source-lock.v2"
        or lock.get("sources", {}).get(RESULT_PATH)
        != hashlib.sha256(result_bytes).hexdigest()
    ):
        raise ValueError("Historical metadata result differs from report source lock")
    result = json.loads(result_bytes)
    if result["verdict"] != "pass_scoped_metadata_bundle":
        raise ValueError("Independent metadata verdict changed")
    if len(result["checks"]) != 8 or not all(
        item["passed"] is True for item in result["checks"]
    ):
        raise ValueError("Independent metadata checks are incomplete")
    if len(result["mutation_results"]) != 9 or set(
        result["mutation_results"].values()
    ) != {"StudyInputProductError"}:
        raise ValueError("Adversarial refusal evidence changed")
    if set(result["product_hashes"]) != MEMBERS:
        raise ValueError("Historical product inventory changed")
    for member, expected in result["product_hashes"].items():
        path = PRODUCT / member
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Current governed product differs: {member}")
    _validate_retained_boundaries(result)
    print(
        "five governed outputs agree with the source-locked result; recorded checks were not rerun"
    )


def _validate_retained_boundaries(result: dict[str, Any]) -> None:
    """Compare the historical verdict with its retained, hash-checked ledgers."""
    product = json.loads((PRODUCT / "report.json").read_text(encoding="utf-8"))
    manifest = json.loads((PRODUCT / "manifest.json").read_text(encoding="utf-8"))
    with (PRODUCT / "records.jsonl").open(encoding="utf-8") as stream:
        records = [json.loads(line) for line in stream]
    with (PRODUCT / "primary-source-crosswalk.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        crosswalk = list(csv.DictReader(stream))
    with (PRODUCT / "refusals.csv").open(newline="", encoding="utf-8") as stream:
        refusals = list(csv.DictReader(stream))
    locators = [row["source_locator"] for row in records]
    crosswalk_locators = [row["source_locator"] for row in crosswalk]
    if len(locators) != len(set(locators)) or Counter(locators) != Counter(
        crosswalk_locators
    ):
        raise ValueError("Metadata and crosswalk source identities differ")
    checks = result["checks"]
    closure = next(
        (
            row
            for row in checks
            if row.get("id") == "ESB-006-denominator-and-refusal-closure"
        ),
        None,
    )
    if closure is None:
        raise ValueError("Historical denominator check is missing")
    requirements = closure["detail"]["requirement_counts"]
    pairs = Counter((row["source_locator"], row["requirement"]) for row in refusals)
    expected_pairs = {
        (locator, requirement) for locator in locators for requirement in requirements
    }
    if (
        len(requirements) != 4
        or set(pairs) != expected_pairs
        or any(count != 1 for count in pairs.values())
    ):
        raise ValueError("Metadata requirement refusal coverage differs")
    observed_requirements = Counter(row["requirement"] for row in refusals)
    if any(
        type(value) is not int or observed_requirements[key] != value
        for key, value in requirements.items()
    ):
        raise ValueError("Historical requirement counts differ from retained refusals")
    denominator = product["denominators"]
    counts = result["counts"]
    n = len(records)
    for value in (
        counts["metadata_rows"],
        denominator["publication_metadata_records"],
        denominator["expected_study_records"],
        denominator["crosswalk_ledger_records"],
        closure["detail"]["metadata_records"],
        closure["detail"]["crosswalk_records"],
    ):
        if type(value) is not int or value != n:
            raise ValueError(
                "Historical metadata denominator differs from retained ledgers"
            )
    for value in (
        denominator["refusal_ledger_records"],
        closure["detail"]["refusal_records"],
    ):
        if type(value) is not int or value != len(refusals):
            raise ValueError(
                "Historical refusal denominator differs from retained ledger"
            )
    if (
        type(counts["columns"]) is not int
        or type(counts["worksheet_rows"]) is not int
        or counts["columns"] != len(manifest["source"]["header"])
        or counts["worksheet_rows"] != max(row["worksheet_row"] for row in records)
    ):
        raise ValueError("Historical workbook dimensions differ from retained metadata")
    fields = [value for row in records for value in row["values"]]
    if (
        type(counts["null_cells"]) is not int
        or type(counts["exact_zero_tokens"]) is not int
        or counts["null_cells"] != sum(value["raw"] is None for value in fields)
        or counts["exact_zero_tokens"] != sum(value["raw"] == "0" for value in fields)
    ):
        raise ValueError("Historical metadata cell counts differ")
    raw_counts = Counter(
        value["raw"]
        for value in fields
        if value["column"] == "DataRestricted/NotRestriced"
    )
    recorded_counts = counts["restriction_counts"]
    if (
        len(recorded_counts) != len(raw_counts)
        or len({row["raw"] for row in recorded_counts}) != len(recorded_counts)
        or any(
            type(row["record_count"]) is not int
            or raw_counts[row["raw"]] != row["record_count"]
            for row in recorded_counts
        )
    ):
        raise ValueError("Historical restriction-label counts differ")
    claims = result["claim_boundary"]
    zero_claims = {
        "historical_chronologies_authenticated": "authenticated_historical_chronology_records",
        "historical_current_revision_matches": "authenticated_historical_current_revision_matches",
        "historical_primary_pollen_counts_authenticated": "authenticated_primary_pollen_count_records",
        "per_sequence_rights_cleared": "rights_cleared_records",
    }
    for claim, field in zero_claims.items():
        if (
            type(claims[claim]) is not int
            or type(denominator[field]) is not int
            or claims[claim] != denominator[field]
            or denominator[field] != 0
        ):
            raise ValueError("Historical source or rights claim boundary changed")
    if (
        type(claims["publication_metadata_rows_authenticated"]) is not int
        or claims["publication_metadata_rows_authenticated"] != n
    ):
        raise ValueError("Historical publication metadata denominator changed")
    for claim in (
        "essd_full_reproduction",
        "publication_specific_r_executed",
        "pft_discrepancy_resolved",
        "scientific_approval",
    ):
        if claims[claim] is not False:
            raise ValueError("Historical claim boundary changed")
    for field in (
        "historical_chronology_inputs_recovered",
        "historical_current_revision_crosswalk_completed",
        "historical_primary_pollen_inputs_recovered",
        "per_sequence_rights_cleared",
        "independent_measured_vegetation_truth",
        "native_r_parity_certified",
        "publication_allowed",
        "whole_paper_reproduction_certified",
        "original_profile_r_rerun_executed",
        "pft_discrepancy_resolved",
        "scientifically_accepted",
    ):
        if product["claims"][field] is not False:
            raise ValueError("Retained product claim boundary changed")
    if product["claims"]["scientific_acceptance"] != "not_evaluated":
        raise ValueError("Retained scientific acceptance boundary changed")


if __name__ == "__main__":
    main()
