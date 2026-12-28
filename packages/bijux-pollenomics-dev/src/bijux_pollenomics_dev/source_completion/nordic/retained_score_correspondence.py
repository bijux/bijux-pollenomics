"""Qualify a same-runtime Nordic rescore without rewriting historical evidence."""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sys
from typing import Any

from .prediction_scope import HISTORICAL_ORIGIN

HISTORICAL = Path("docs/report/regions/nordic/direct-pollen/source-correspondence.json")
PRODUCER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/"
    "source_completion/nordic_direct_pollen.py"
)
PRODUCTS = (
    "cohort.csv",
    "coverage.csv",
    "predictions-DK.json",
    "predictions-FI.json",
    "predictions-NO.json",
    "predictions.csv",
    "scores.csv",
    "site-scores.csv",
    "training-sources.csv",
)
RETAINED_CONTRIBUTOR_SECTION = (
    "The country prediction JSON files contain captured contributor records for 0 of 4629 baseline predictions. Where present, each record retains selected group and site IDs, the represented unnormalized coefficients and their denominator, the closed input compositions, and the target distances. A zero coefficient remains visible even when a selected weight underflows. Training-mean distances are contextual and were not used in its calculation.\n\n"
    "These are computational contributors to the represented pollen baseline, not causal ecological influence or an effective sample size. Their presence alone is not an independent reconstruction or numerical error bound. The ridge model is not described as a weighted mixture. Historical prediction files may predate contributor capture."
)


def _hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def qualify(
    repository: Path,
    previous_source: Path,
    prepared: Path,
    previous_output: Path,
    candidate_output: Path,
) -> dict[str, Any]:
    """Compare retained predictions through two identified scoring producers.

    The caller executes both scorers on the same inputs and runtime. This
    comparison checks their supplied products; it does not authenticate process
    execution, prove a floating-point error bound or establish scientific review.
    """
    receipt_path = repository / HISTORICAL
    receipt = json.loads(receipt_path.read_bytes())
    lock = json.loads((repository / "reports/source-lock.json").read_bytes())
    if _hash(receipt_path) != lock["sources"][HISTORICAL.as_posix()]:
        raise ValueError("Historical correspondence identity differs")
    previous_hash = _hash(previous_source)
    if (
        previous_hash
        != receipt["qualified_current_preparation_and_scoring_producer"]["sha256"]
    ):
        raise ValueError("Previously qualified producer differs")
    candidate_hash = _hash(repository / PRODUCER)
    inputs = json.loads((prepared / "input-manifest.json").read_bytes())
    if inputs["runner_sha256"] != candidate_hash:
        raise ValueError("Prepared candidate producer identity differs")
    shared = receipt["preparation"]["shared_file_sha256"]
    if any(_hash(prepared / path) != digest for path, digest in shared.items()):
        raise ValueError("Prepared training or metadata identity differs")

    old_manifest = json.loads((previous_output / "manifest.json").read_bytes())
    new_manifest = json.loads((candidate_output / "manifest.json").read_bytes())
    if (
        old_manifest["input_identity"] != inputs
        or new_manifest["input_identity"] != inputs
    ):
        raise ValueError("Rescore input identities differ")
    if new_manifest.get("prediction_capture_origin") != HISTORICAL_ORIGIN or {
        k: v for k, v in old_manifest.items() if k != "results_sha256"
    } != {
        k: v
        for k, v in new_manifest.items()
        if k not in {"results_sha256", "prediction_capture_origin"}
    }:
        raise ValueError("Rescore manifests differ beyond the reader")
    if (
        old_manifest["prediction_counts"]
        != receipt["retained_publication"]["prediction_counts"]
    ):
        raise ValueError("Rescore prediction population differs")
    if old_manifest["scored_rows"] != receipt["retained_publication"]["scored_rows"]:
        raise ValueError("Rescore scoring population differs")
    if (
        old_manifest["prediction_sha256"]
        != receipt["retained_publication"]["prediction_sha256"]
    ):
        raise ValueError("Rescore did not use the retained predictions")

    hashes = {}
    historical_matches = []
    for name in PRODUCTS:
        before = _hash(previous_output / name)
        if before != _hash(candidate_output / name):
            raise ValueError(f"Same-runtime rescore product differs: {name}")
        hashes[name] = before
        if before == receipt["retained_publication"]["matched_product_sha256"][name]:
            historical_matches.append(name)
    for country, digest in old_manifest["prediction_sha256"].items():
        if hashes[f"predictions-{country}.json"] != digest:
            raise ValueError("Rescore prediction file identity differs")
    for field, name in (
        ("cohort_sha256", "cohort.csv"),
        ("coverage_sha256", "coverage.csv"),
        ("prediction_table_sha256", "predictions.csv"),
        ("scores_sha256", "scores.csv"),
        ("site_scores_sha256", "site-scores.csv"),
        ("training_sources_sha256", "training-sources.csv"),
    ):
        if old_manifest[field] != hashes[name]:
            raise ValueError(f"Rescore manifest product identity differs: {name}")

    previous_report = (previous_output / "RESULTS.md").read_text()
    candidate_report = (candidate_output / "RESULTS.md").read_text()
    marker = "## Baseline contributors\n\n"
    following = "\n\nSite-macro scores "
    if candidate_report.count(marker) != 1:
        raise ValueError("Candidate contributor section differs")
    prefix, section_and_suffix = candidate_report.split(marker, 1)
    section, separator, suffix = section_and_suffix.partition(following)
    if (
        not separator
        or prefix + "Site-macro scores " + suffix != previous_report
        or section != RETAINED_CONTRIBUTOR_SECTION
    ):
        raise ValueError("Candidate reader differs beyond the contributor section")
    if old_manifest["results_sha256"] != _hash(
        previous_output / "RESULTS.md"
    ) or new_manifest["results_sha256"] != _hash(candidate_output / "RESULTS.md"):
        raise ValueError("Rescore reader digest differs")
    if (
        old_manifest["results_sha256"]
        != receipt["retained_publication"]["matched_product_sha256"]["RESULTS.md"]
    ):
        raise ValueError("Previously qualified reader differs from its retained body")
    return {
        "schema": "nordic-retained-score-correspondence.v1",
        "historical_correspondence_sha256": _hash(receipt_path),
        "comparison_generator_sha256": _hash(Path(__file__)),
        "comparison_runtime": {
            "python": sys.version.split()[0],
            "system": platform.system(),
            "machine": platform.machine(),
            "numpy": version("numpy"),
            "scipy": version("scipy"),
        },
        "previous_producer_sha256": previous_hash,
        "candidate_producer_sha256": candidate_hash,
        "prepared_input_manifest_sha256": _hash(prepared / "input-manifest.json"),
        "shared_preparation_sha256": shared,
        "same_runtime_product_sha256": hashes,
        "same_runtime_prediction_counts": old_manifest["prediction_counts"],
        "same_runtime_scored_rows": old_manifest["scored_rows"],
        "historical_byte_matching_products": historical_matches,
        "previous_reader_sha256": old_manifest["results_sha256"],
        "candidate_reader_sha256": new_manifest["results_sha256"],
        "reader_change": "Only the contributor-coverage section was added.",
        "limits": "Comparison of supplied same-runtime outputs; process execution and source authenticity are not independently authenticated. Historical byte matches are listed separately. No independent scientific review, ecological validity or numerical error bound is established.",
    }


def main() -> None:
    """Write a reproducible account of a selected retained-score comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "previous-source",
        "prepared",
        "previous-output",
        "candidate-output",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            qualify(
                args.repository,
                args.previous_source,
                args.prepared,
                args.previous_output,
                args.candidate_output,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
