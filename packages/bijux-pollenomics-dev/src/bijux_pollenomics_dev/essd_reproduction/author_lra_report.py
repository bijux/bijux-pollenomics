"""Retain bounded negative and scored author LRA development outcomes."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any, cast

from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.analysis.lra_validation.experiments import (
    read_withheld_predictions,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_csv(
    path: Path, fields: tuple[str, ...], rows: list[dict[str, object]]
) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def _require_matching_ring_counts(kreg: int, kloc: int, cover: int) -> None:
    """Refuse a missing or extra ring in any paired numerical table."""
    if not kreg == kloc == cover:
        raise ValueError("Author analytical numerical axes changed")


def summarize_author_lra(
    inputs: Path, predictions: Path, cache_root: Path, output: Path
) -> Path:
    """Authenticate source, folds and numerical products before summarizing."""
    inputs, predictions, cache_root, output = (
        path.resolve() for path in (inputs, predictions, cache_root, output)
    )
    if output.exists() or output.is_symlink():
        raise ValueError("Absent output destination required")
    source = json.loads((inputs / "source-report.json").read_text())
    if (
        source["schema_version"] != "author-lra-development-inputs.v1"
        or source["experiment_sha256"] != _sha(inputs / "experiment.json")
        or len(source["eligible_sites"]) != 15
    ):
        raise ValueError("Author development input identity differs")
    prediction_sha = _sha(predictions / "manifest.json")
    _, manifest, folds, scored, methods = read_withheld_predictions(
        predictions, expected_manifest_sha256=prediction_sha
    )
    scientific = cast(dict[str, Any], manifest["scientific_payload"])
    if (
        len(folds) != 15
        or len(methods) != 3
        or scientific["requested_folds"] != 15
        or scientific["requested_predictions"] != 45
        or scientific["generated_predictions"] != len(scored)
    ):
        raise ValueError("Author LRA fold or method denominator differs")
    failures: list[dict[str, Any]] = json.loads(
        (predictions / "failures.json").read_text()
    )
    fold_rows = [
        {
            "target_record_id": row["record_ids"][0],
            "fold_id": row["fold_id"],
            "status": row["status"],
            "reason_code": row["reason_code"],
        }
        for row in failures
    ]
    if len(fold_rows) != len(failures) or len({x["fold_id"] for x in fold_rows}) != len(
        fold_rows
    ):
        raise ValueError("Author LRA terminal fold accounting differs")

    receipts = []
    for path in sorted(predictions.glob("batches/fold-*/items/*/receipt.json")):
        receipt = json.loads(path.read_text())
        if receipt["item_status"] != "completed":
            raise ValueError("Author LRA training item did not complete")
        receipts.append(receipt)
    if not receipts or len(receipts) != 195:
        raise ValueError("Author LRA training item denominator differs")
    unique: dict[str, dict[str, Any]] = {}
    for receipt in receipts:
        product = receipt["product"]
        directory = Path(product["directory"]).resolve()
        if not directory.is_relative_to(cache_root) or directory.parent != cache_root:
            raise ValueError("Numerical product escapes the declared cache")
        digest = product["manifest_sha256"]
        if digest in unique:
            if unique[digest]["directory"] != directory:
                raise ValueError("Numerical identity has multiple locations")
            continue
        read_lra_product(directory, expected_manifest_sha256=digest)
        unique[digest] = {"directory": directory, "item_id": receipt["item_id"]}

    cover_rows: list[dict[str, Any]] = []
    for digest, item in sorted(unique.items()):
        product_root = Path(item["directory"])
        request = json.loads((product_root / "request.json").read_text())
        taxa = request["taxa"]
        counts = request["local"]["samples"][0]["counts"]
        ppe = [parameter["ppe"] for parameter in request["parameters"]]
        if (
            len(taxa) != 31
            or len(counts) != len(taxa)
            or len(ppe) != len(taxa)
            or [parameter["taxon"] for parameter in request["parameters"]] != taxa
        ):
            raise ValueError("Author analytical taxon axes changed")
        regional = _read_rows(
            product_root / "numerical/regional_reveals/reconstruction.csv"
        )
        kreg = _read_rows(product_root / "numerical/local_love/aux_Kreg.csv")
        kloc = _read_rows(product_root / "numerical/local_love/aux_Kloc.csv")
        rows = _read_rows(product_root / "numerical/local_love/cover_mean.csv")
        if len(regional) != 1:
            raise ValueError("Author analytical numerical axes changed")
        _require_matching_ring_counts(len(kreg), len(kloc), len(rows))
        weighted = [
            count / parameter for count, parameter in zip(counts, ppe, strict=True)
        ]
        weighted_total = sum(weighted)
        if weighted_total <= 0:
            raise ValueError("Author local pollen has no positive PPE-weighted mass")
        regional_cover = [float(regional[0][taxon + ".mean"]) / 100 for taxon in taxa]
        for index, row in enumerate(rows):
            if (
                row["index"] != kreg[index]["index"]
                or row["index"] != kloc[index]["index"]
            ):
                raise ValueError("Author analytical ring axes changed")
            values = [float(row[taxon]) for taxon in taxa]
            if len(values) != 31 or not all(math.isfinite(x) for x in values):
                raise ValueError("Author LOVE cover axis or finite domain changed")
            regional_kernel = [float(kreg[index][taxon]) for taxon in taxa]
            local_kernel = [float(kloc[index][taxon]) for taxon in taxa]
            denominator = sum(
                value * kernel
                for value, kernel in zip(regional_cover, local_kernel, strict=True)
            )
            if not math.isfinite(denominator) or denominator <= 0:
                raise ValueError("Author analytical regional denominator changed")
            correction = [
                value * kernel / denominator
                for value, kernel in zip(regional_cover, regional_kernel, strict=True)
            ]
            correction_total = sum(correction)
            replayed = [
                weight / weighted_total * (1 + correction_total) - regional_term
                for weight, regional_term in zip(weighted, correction, strict=True)
            ]
            residual = max(
                abs(actual - expected)
                for actual, expected in zip(values, replayed, strict=True)
            )
            zero_local_positive_regional = sum(
                count == 0 and regional_term > 0
                for count, regional_term in zip(counts, correction, strict=True)
            )
            if residual > 1e-10:
                raise ValueError("Author analytical LOVE equation replay differs")
            cover_rows.append(
                {
                    "product_manifest_sha256": digest,
                    "training_record_id": item["item_id"],
                    "ring_mean_m": row["index"],
                    "minimum_fraction": min(values),
                    "maximum_fraction": max(values),
                    "fraction_sum": sum(values),
                    "negative_taxa": sum(x < -1e-12 for x in values),
                    "above_one_taxa": sum(x > 1 + 1e-12 for x in values),
                    "equation_max_abs_residual": residual,
                    "zero_local_positive_regional_taxa": zero_local_positive_regional,
                }
            )
    negative = sum(row["negative_taxa"] > 0 for row in cover_rows)
    out_of_range = sum(row["above_one_taxa"] > 0 for row in cover_rows)
    if len(unique) != 27 or len(cover_rows) != 54 or negative != 54:
        raise ValueError("Author pilot numerical diagnostic changed")

    output.mkdir(parents=True)
    _write_csv(
        output / "folds.csv",
        ("target_record_id", "fold_id", "status", "reason_code"),
        fold_rows,
    )
    _write_csv(
        output / "cover-diagnostics.csv",
        (
            "product_manifest_sha256",
            "training_record_id",
            "ring_mean_m",
            "minimum_fraction",
            "maximum_fraction",
            "fraction_sum",
            "negative_taxa",
            "above_one_taxa",
            "equation_max_abs_residual",
            "zero_local_positive_regional_taxa",
        ),
        cover_rows,
    )
    report = {
        "schema_version": "author-lra-development-report.v1",
        "source_manifest_sha256": source["source_manifest_sha256"],
        "experiment_sha256": source["experiment_sha256"],
        "prediction_manifest_sha256": prediction_sha,
        "prediction_scientific_content_sha256": manifest["scientific_content_sha256"],
        "eligible_sites": source["eligible_sites"],
        "zero_count_sites": source["zero_count_sites"],
        "source_pollen_count": source["total_count"],
        "requested_folds": len(folds),
        "requested_method_predictions": scientific["requested_predictions"],
        "generated_method_predictions": len(scored),
        "failed_folds_by_reason": dict(Counter(x["reason_code"] for x in failures)),
        "training_items_completed": len(receipts),
        "training_cache_hits": sum(bool(x["cache_hit"]) for x in receipts),
        "unique_numerical_products": len(unique),
        "local_cover_ring_rows": len(cover_rows),
        "ring_rows_with_negative_cover": negative,
        "ring_rows_with_cover_above_one": out_of_range,
        "ring_rows_with_zero_local_positive_regional": sum(
            row["zero_local_positive_regional_taxa"] > 0 for row in cover_rows
        ),
        "zero_local_positive_regional_taxon_cells": sum(
            row["zero_local_positive_regional_taxa"] for row in cover_rows
        ),
        "equation_max_abs_residual": max(
            row["equation_max_abs_residual"] for row in cover_rows
        ),
        "minimum_cover_fraction": min(row["minimum_fraction"] for row in cover_rows),
        "maximum_cover_fraction": max(row["maximum_fraction"] for row in cover_rows),
        "age_support_bp": source["age_support_bp"],
        "ring_geometry": source["ring_geometry"],
        "interpretation": "exploratory author-prepared numerical failure; no vegetation accuracy or Nordic LRA claim",
    }
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return output


def main() -> None:
    """Run the CLI to retain bounded negative and scored author LRA development outcomes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--cache-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summarize_author_lra(
        args.inputs, args.predictions, args.cache_root, args.output
    )
    print(result / "report.json")


if __name__ == "__main__":
    main()
