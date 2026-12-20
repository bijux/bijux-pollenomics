"""Check represented AADR reconciliation claims against a serialized report.

The formal checker receives canonical claims; it does not authenticate the
source, verify the Python decoder or establish scientific admission.
"""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess

from bijux_pollenomics.adna.species.homo_sapiens.materialization.reconciliation import (
    _chronology_claim,
    _coordinate_claim,
    reconcile_aadr_panels,
)
from bijux_pollenomics.collection.sources.aadr.materialization.accountability.political_entities import (
    reconcile_source_reported_political_entities,
)
from bijux_pollenomics.collection.sources.aadr.materialization.accountability.validation import (
    validate_aadr_source_accountability_receipt,
)
from bijux_pollenomics.collection.sources.aadr.materialization.inputs import (
    load_aadr_release_inputs,
)

COUNTRIES = {"DK": "Denmark", "FI": "Finland", "NO": "Norway", "SE": "Sweden"}
MAX_ROWS = 5000
MAX_GROUPS = 256
MAX_WITNESS_BYTES = 16 * 1024 * 1024


def _encode(value: object) -> object:
    if isinstance(value, Decimal):
        parts = value.as_tuple()
        if (
            not value.is_finite()
            or not isinstance(parts.exponent, int)
            or len(parts.digits) > 256
            or abs(parts.exponent) > 256
        ):
            raise ValueError("AADR decimal exceeds the bounded witness domain")
        exact = Fraction(value)
        return ["decimal", str(exact.numerator), str(exact.denominator)]
    if isinstance(value, str):
        return ["text", value]
    if isinstance(value, tuple):
        return ["tuple", *(_encode(item) for item in value)]
    raise TypeError("Unsupported AADR claim in the bounded witness")


def _claim(value: object | None) -> str | None:
    if value is None:
        return None
    encoded = json.dumps(_encode(value), ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > 4096:
        raise ValueError("AADR claim exceeds the bounded witness domain")
    return encoded


def _identity(root: Path, path: str) -> dict[str, object]:
    source = root / path
    data = source.read_bytes()
    return {"path": path, "bytes": len(data), "sha256": sha256(data).hexdigest()}


def verify(root: Path, output: Path, checker: Path) -> int:
    """Bind the supplied report and actual reconciler to a bounded Lean check."""
    root = root.resolve(strict=True)
    report_bytes = (output / "report.json").read_bytes()
    report = json.loads(report_bytes)
    if report["schema_version"] not in {
        "aadr-nordic-entity-account.v1",
        "aadr-nordic-country-support.v1",
    }:
        raise ValueError("Unsupported AADR report")
    if (
        report["map_admitted"] is not False
        or report["scientifically_admitted"] is not False
    ):
        raise ValueError("AADR admission posture differs")
    receipt_path = (
        "data/adna/species/homo_sapiens/review/aadr_v66_source_accountability.json"
    )
    if report["source_accountability"] != _identity(root, receipt_path):
        raise ValueError("AADR source accountability identity differs")
    receipt = json.loads((root / receipt_path).read_bytes())
    validate_aadr_source_accountability_receipt(receipt)
    inputs = load_aadr_release_inputs(root / "data", "v66")
    names = [table.source.dataset_name for table in inputs.source_tables]
    if len(names) != len(set(names)) or any(
        ":" in name or ";" in name for name in names
    ):
        raise ValueError("AADR source references are ambiguous")
    actual_inputs = [
        _identity(root, path.relative_to(root).as_posix()) for path, _ in inputs.files
    ]
    if actual_inputs != report["source_inputs"]:
        raise ValueError("AADR source identities differ from the report")
    expected_sources = {
        item["path"]: item["sha256"] for item in receipt["input_artifacts"]
    }
    if {item["path"]: item["sha256"] for item in actual_inputs} != expected_sources:
        raise ValueError(
            "AADR source identities differ from the accountability receipt"
        )
    published: dict[str, set[str]] = {}
    country_inputs = []
    for code, country in COUNTRIES.items():
        slug = country.lower()
        relative = f"docs/report/countries/{slug}/{slug}_aadr_v66_samples.csv"
        country_inputs.append(_identity(root, relative))
        with (root / relative).open(newline="", encoding="utf-8") as stream:
            country_rows = list(csv.DictReader(stream))
        identifiers = {item["genetic_id"] for item in country_rows}
        if len(identifiers) != len(country_rows) or any(
            item["political_entity"] != country for item in country_rows
        ):
            raise ValueError("AADR country sample identity differs")
        published[code] = identifiers
    if country_inputs != report["country_sample_products"]:
        raise ValueError("AADR country sample identities differ from the report")
    decision_bytes = (output / "decisions.csv").read_bytes()
    decision_identity = report["decision_file"]
    if (
        decision_identity["path"] != "decisions.csv"
        or decision_identity["bytes"] != len(decision_bytes)
        or decision_identity["sha256"] != sha256(decision_bytes).hexdigest()
    ):
        raise ValueError("AADR decision identity differs")
    decisions = list(
        csv.DictReader(io.StringIO(decision_bytes.decode("utf-8"), newline=""))
    )
    if len(decisions) != decision_identity["rows"] or len(decisions) > MAX_ROWS:
        raise ValueError("AADR decision count exceeds the bounded witness domain")
    observed = {row["genetic_id"]: row for row in decisions}
    if len(observed) != len(decisions):
        raise ValueError("AADR report duplicates a source ID")
    reconciled = reconcile_aadr_panels(inputs.source_tables)
    dispositions = {
        item.genetic_id: item.disposition
        for item in reconcile_source_reported_political_entities(reconciled)
    }
    selected = [
        record
        for record in reconciled.records
        if dispositions[record.genetic_id] in COUNTRIES
    ]
    if set(observed) != {record.genetic_id for record in selected}:
        raise ValueError("AADR report and source populations differ")
    witness = []
    for record in selected:
        row = observed[record.genetic_id]
        if row["country"] != dispositions[record.genetic_id]:
            raise ValueError("AADR source country disposition differs")
        is_published = record.genetic_id in published[row["country"]]
        expected_decision = "published" if is_published else "excluded"
        expected_reason = (
            "country_sample_product" if is_published else "coordinate_missing"
        )
        if (row["decision"], row["reason"]) != (expected_decision, expected_reason):
            raise ValueError("AADR source-to-country decision differs")
        references = ";".join(
            f"{link.dataset_name}:{link.source_record_number}"
            for link in record.source_rows
        )
        if row["source_rows"] != references:
            raise ValueError("AADR source row references differ")
        evidence = record.source_evidence_rows
        if not evidence or len(evidence) > MAX_GROUPS:
            raise ValueError("AADR source group exceeds the bounded witness domain")
        coordinate_claims = [
            _claim(_coordinate_claim(item.coordinates)) for item in evidence
        ]
        chronology_claims = [_chronology_claim(item.chronology) for item in evidence]
        coordinate_conflict = record.coordinate_status == "conflict"
        chronology_conflict = record.chronology_status == "conflict"
        statuses = {item.coordinates.status for item in evidence} - {"missing"}
        coordinate_status = (
            "conflict"
            if coordinate_conflict or len(statuses) > 1
            else next(iter(statuses), "missing")
        )
        if (is_published and coordinate_status != "admitted") or (
            not is_published and coordinate_status != "missing"
        ):
            raise ValueError("AADR source-to-country coordinate admission differs")
        if report["schema_version"] == "aadr-nordic-country-support.v1":
            group_statuses = ";".join(
                group.evidence.status for group in record.coordinate_groups
            )
            if (
                row["coordinate_groups"] != str(len(record.coordinate_groups))
                or row["coordinate_group_statuses"] != group_statuses
                or row["coordinate_reconciliation_status"] != record.coordinate_status
            ):
                raise ValueError("AADR serialized coordinate groups differ")
        chronological = [item.chronology for item in evidence]
        if chronology_conflict:
            chronology_status, chronology_reason = "conflict", "conflict"
        elif any(
            item.refusal_reason_code == "invalid_numeric_evidence"
            for item in chronological
        ):
            chronology_status, chronology_reason = "refused", "invalid_numeric_evidence"
        elif any(item.evaluation_status == "review_required" for item in chronological):
            chronology_status, chronology_reason = (
                "review_required",
                "method_specific_policy_required",
            )
        else:
            chronology_status, chronology_reason = (
                "refused",
                "source_chronology_missing",
            )
        if (
            row["coordinate_status"],
            row["chronology_status"],
            row["chronology_reason"],
        ) != (coordinate_status, chronology_status, chronology_reason):
            raise ValueError("AADR serialized evidence decision differs")
        witness.append(
            {
                "coordinates": coordinate_claims,
                "methods": [_claim(claim[0]) for claim in chronology_claims],
                "means": [_claim(claim[1]) for claim in chronology_claims],
                "deviations": [_claim(claim[2]) for claim in chronology_claims],
                "fullDates": [_claim(claim[3]) for claim in chronology_claims],
                "coordinateConflict": coordinate_conflict,
                "chronologyConflict": chronology_conflict,
            }
        )
    payload = json.dumps(
        {"rows": witness}, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    if len(payload) > MAX_WITNESS_BYTES:
        raise ValueError("AADR witness exceeds the bounded size")
    inputs.verify_unchanged()
    result = subprocess.run(
        [str(checker)], input=payload, capture_output=True, check=False, timeout=60
    )
    if result.returncode != 0 or result.stdout != b"aadr-evidence-accepted\n":
        raise ValueError("AADR evidence checker refused the supplied claims")
    inputs.verify_unchanged()
    if (output / "report.json").read_bytes() != report_bytes or (
        output / "decisions.csv"
    ).read_bytes() != decision_bytes:
        raise ValueError("AADR report changed during verification")
    if report["source_accountability"] != _identity(
        root, receipt_path
    ) or country_inputs != [
        _identity(root, str(item["path"])) for item in country_inputs
    ]:
        raise ValueError("AADR evidence changed during verification")
    return len(witness)


def main() -> None:
    """Check one report against its source inputs and supplied checker."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    args = parser.parse_args()
    print(
        f"checked {verify(args.repository, args.report, args.checker)} AADR source IDs"
    )


if __name__ == "__main__":
    main()
