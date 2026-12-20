"""Compare retained Sämbosjön source ages with the published EPD age table."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.ci.report_rebuild.source_contracts.pangaea_epd_age_table import (
    SOURCE_ID,
    TABLE,
    TABLE_SHA256,
    validated_epd_age_table,
)

from .sambosjon import PINNED_INPUTS, STUDY

DESCRIPTOR = Path("configs/ci/qualified-report-sources/solsoe-published-epd-ages.json")
SAMPLES = STUDY / "age-bounds/samples.csv"
AGE_REPORT = STUDY / "age-bounds/report.json"
FIELDS = (
    ("point_cal_bp", "Age dated [ka BP]"),
    ("younger_cal_bp", "Age min [ka]"),
    ("older_cal_bp", "Age max [ka]"),
)


def _decimal(value: str) -> Fraction:
    if not isinstance(value, str) or not value or len(value) > 64:
        raise ValueError("invalid age or depth")
    try:
        result = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("invalid age or depth") from error
    if not result.is_finite():
        raise ValueError("non-finite age or depth")
    if len(result.as_tuple().digits) > 32 or not -18 <= result.adjusted() <= 18:
        raise ValueError("age or depth magnitude exceeds comparison domain")
    return Fraction(result)


def compare(table: bytes, samples: bytes) -> dict[str, Any]:
    """Match literal event/ID and depth; preserve distinct source identities."""
    text = table.decode("utf-8-sig")
    lines = text.splitlines()
    header = next(
        (index for index, line in enumerate(lines) if line.startswith("Event\tID\t")),
        None,
    )
    if header is None or "https://doi.org/10.1594/PANGAEA.804596" not in "\n".join(
        lines[:header]
    ):
        raise ValueError("published age table header or DOI differs")
    reader = csv.DictReader(lines[header:], delimiter="\t")
    if reader.fieldnames is None or len(reader.fieldnames) != len(
        set(reader.fieldnames)
    ):
        raise ValueError("published age table columns are ambiguous")
    source: dict[Fraction, tuple[int, dict[str, str]]] = {}
    for line_number, row in enumerate(reader, start=header + 2):
        if row["Event"] != "SAMBOTOT":
            continue
        if None in row or any(value is None for value in row.values()):
            raise ValueError("published event row is malformed")
        if row["ID"] != "573":
            raise ValueError("published event owner differs")
        depth = _decimal(row["Depth sed [m]"]) * 100
        if depth in source:
            raise ValueError("duplicate published depth")
        source[depth] = (line_number, row)
    ledger_reader = csv.DictReader(io.StringIO(samples.decode("utf-8")))
    if ledger_reader.fieldnames is None or len(ledger_reader.fieldnames) != len(
        set(ledger_reader.fieldnames)
    ):
        raise ValueError("selected sample columns are ambiguous")
    ledger = list(ledger_reader)
    observed: set[Fraction] = set()
    sample_ids: set[str] = set()
    claim_ids: set[str] = set()
    rows: list[dict[str, Any]] = []
    for sample in ledger:
        if None in sample or any(value is None for value in sample.values()):
            raise ValueError("selected sample row is malformed")
        sample_id = sample["sample_id"]
        claim_id = sample["selected_age_claim_id"]
        depth = _decimal(sample["source_depth_cm"])
        if (
            not sample_id
            or not claim_id
            or sample_id in sample_ids
            or claim_id in claim_ids
            or depth in observed
        ):
            raise ValueError("duplicate or missing selected sample identity")
        sample_ids.add(sample_id)
        claim_ids.add(claim_id)
        observed.add(depth)
        match = source.get(depth)
        if match is None:
            raise ValueError("published depth is missing")
        line_number, original = match
        deltas: dict[str, str] = {}
        for selected_field, published_field in FIELDS:
            selected_age = _decimal(sample[selected_field])
            published_age = _decimal(original[published_field]) * 1000
            deltas[selected_field] = str(abs(selected_age - published_age))
        rows.append(
            {
                "sample_id": sample_id,
                "source_depth_cm": sample["source_depth_cm"],
                "selected_age_claim_id": claim_id,
                "published_table_line": line_number,
                "published_ages_ka": {field: original[field] for _, field in FIELDS},
                "selected_ages_years": {field: sample[field] for field, _ in FIELDS},
                "nominal_bin_id": sample["nominal_bin_id"],
                "interval_overlap_bin_ids": sample["interval_overlap_bin_ids"],
                "crosses_bin_boundary": sample["crosses_bin_boundary"],
                "absolute_difference_years": deltas,
                "within_half_year": all(
                    Fraction(value) <= Fraction(1, 2) for value in deltas.values()
                ),
            }
        )
    if not rows or observed != set(source):
        raise ValueError("published and selected depth populations differ")
    return {
        "schema_version": "sambosjon-published-age-correspondence.v1",
        "published_event": "SAMBOTOT",
        "published_id": "573",
        "published_source_doi": "10.1594/PANGAEA.804596",
        "published_license": "CC-BY-3.0",
        "published_acquisition_custody": "not_established",
        "selected_samples": len(rows),
        "samples_with_all_fields_within_half_year": sum(
            row["within_half_year"] for row in rows
        ),
        "rows": rows,
        "limits": "Depth and numerical correspondence do not authenticate sample identity, rounding policy, confidence semantics or joint age realizations.",
    }


def run(repository: Path, source_root: Path) -> dict[str, Any]:
    """Read exact owned inputs; reject changed generations before returning."""
    repository = repository.resolve(strict=True)
    qualified = validated_epd_age_table(repository, source_root, DESCRIPTOR)
    path = qualified.inputs[f"external/{SOURCE_ID}/{TABLE}"]
    table = path.read_bytes()
    samples = (repository / SAMPLES).read_bytes()
    report = (repository / AGE_REPORT).read_bytes()
    if (
        sha256(table).hexdigest() != TABLE_SHA256
        or sha256(samples).hexdigest() != PINNED_INPUTS["age-bounds/samples.csv"]
        or sha256(report).hexdigest() != PINNED_INPUTS["age-bounds/report.json"]
    ):
        raise ValueError("published or selected age input changed")
    result = compare(table, samples)
    if result["selected_samples"] != 111:
        raise ValueError("selected sample population changed")
    result["inputs"] = {
        "published_table_sha256": TABLE_SHA256,
        "source_descriptor_sha256": qualified.descriptor_sha256,
        "selected_samples_sha256": sha256(samples).hexdigest(),
        "selected_age_report_sha256": sha256(report).hexdigest(),
    }
    after = validated_epd_age_table(repository, source_root, DESCRIPTOR)
    if (
        after != qualified
        or path.read_bytes() != table
        or (repository / SAMPLES).read_bytes() != samples
        or (repository / AGE_REPORT).read_bytes() != report
    ):
        raise ValueError("published or selected age input changed during comparison")
    return result


def main() -> None:
    """Print the source-qualified Sämbosjön age correspondence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(run(args.repository, args.source_root), indent=2, ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
