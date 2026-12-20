"""Compare pooled and equal-sample pollen targets on the frozen study support."""

from __future__ import annotations

import argparse
from collections import defaultdict
from fractions import Fraction
import gzip
import json
from pathlib import Path
from typing import Any

from ..lilla_gloppsjon_direct_pollen import RELATIONAL
from ..lilla_gloppsjon_direct_pollen_scoring import (
    _target_sample_counts,
    _verify_scoring_inputs,
)
from ..nordic_direct_pollen import TAXA, _read_rows

STUDY = Path("docs/report/regions/nordic/lilla-gloppsjon-direct-pollen")
FREEZE_SHA256 = "bc89f334d95b727d2a051efaa794a131f1d13eee0613f1c32f6e6ace67a6e997"


def target_vectors(
    samples: list[dict[str, int]], taxa: tuple[str, ...]
) -> tuple[dict[str, Fraction], dict[str, Fraction]]:
    """Return pooled-count and equal-sample fractions on one declared axis."""
    if not samples or not taxa or len(set(taxa)) != len(taxa):
        raise ValueError("empty samples or ambiguous taxon axis")
    sample_totals = []
    for sample in samples:
        if set(sample) != set(taxa) or any(
            type(value) is not int or value < 0 for value in sample.values()
        ):
            raise ValueError("sample counts must be nonnegative integers on the axis")
        total = sum(sample.values())
        if total == 0:
            raise ValueError("sample has no counts on the declared axis")
        sample_totals.append(total)
    total = sum(sample_totals)
    pooled = {taxon: Fraction(sum(s[taxon] for s in samples), total) for taxon in taxa}
    equal = {
        taxon: sum(
            (
                Fraction(sample[taxon], n)
                for sample, n in zip(samples, sample_totals, strict=True)
            ),
            Fraction(),
        )
        / len(samples)
        for taxon in taxa
    }
    return pooled, equal


def donor_thickness_inventory(
    repository: Path, manifest: dict[str, Any], candidate_bins: set[int]
) -> dict[str, int]:
    """Match profile sample tokens to their declared site or dataset owner."""
    profile = (
        repository
        / "docs/report/regions/nordic/sambosjon-direct-pollen/inputs/training.json.gz"
    )
    with gzip.open(profile, "rt", encoding="utf-8") as stream:
        training = json.load(stream)
    owners: dict[str, set[str]] = defaultdict(set)
    for owner, source in training.items():
        for bin_id, record in source["bins"].items():
            if int(bin_id) in candidate_bins:
                for token in record["sample_ids"]:
                    owners[token].add(owner)
    normalized = {
        token: token
        if token.startswith("neotoma:sample:")
        else "neotoma:sample:" + token
        for token in owners
    }
    if len(set(normalized.values())) != len(normalized):
        raise ValueError("training sample token aliases collide")
    rows: dict[str, dict[str, Any]] = {}
    needed = set(normalized.values())
    for part in manifest["surfaces"]["samples"]["parts"]:
        for row in _read_rows(repository / RELATIONAL / part["path"]):
            if row["sample_id"] in needed:
                if row["sample_id"] in rows:
                    raise ValueError("training sample owner is duplicated")
                rows[row["sample_id"]] = row
    if set(rows) != needed:
        raise ValueError("training sample owner is missing")
    for token, sample_id in normalized.items():
        row = rows[sample_id]
        for owner in owners[token]:
            country, key = owner.split(":", 1)
            if row["country_code"] != country or not (
                key == row["site_id"] or key == row["dataset_id"].split(":")[-1]
            ):
                raise ValueError("training profile sample and owner differ")
    return {
        "profile_keys": len(training),
        "sample_tokens": len(owners),
        "qualified_sample_tokens": sum(t.startswith("neotoma:sample:") for t in owners),
        "bare_sample_tokens": sum(not t.startswith("neotoma:sample:") for t in owners),
        "missing_source_thickness": sum(
            r["source_thickness"] is None for r in rows.values()
        ),
        "missing_source_depth": sum(r["source_depth"] is None for r in rows.values()),
    }


def compare(repository: Path) -> dict[str, Any]:
    """Recompute descriptive targets using the checked frozen prediction and counts."""
    repository = repository.resolve(strict=True)
    root = repository / STUDY
    scoring, metadata, predictions, manifest = _verify_scoring_inputs(
        repository, root / "inputs", root / "frozen", FREEZE_SHA256
    )
    counts = _target_sample_counts(
        repository / RELATIONAL, manifest, metadata["all_source_sample_ids"]
    )
    groups: dict[int, list[dict[str, int]]] = defaultdict(list)
    for sample_id, claim in metadata["selected_age_claims"].items():
        groups[claim["bin_id"]].append(counts[sample_id]["counts"])
    if set(groups) != set(scoring["candidate_bin_ids"]):
        raise ValueError("selected support differs from the frozen candidate bins")
    prediction = {
        (row["bin_id"], row["method"]): row["fractions"]
        for row in predictions["predictions"]
    }
    if len(prediction) != len(predictions["predictions"]):
        raise ValueError("duplicate frozen prediction")
    means: dict[str, dict[str, Fraction]] = {
        method: {"pooled": Fraction(), "equal_sample": Fraction()}
        for method in scoring["methods"]
    }
    bins = []
    for bin_id, samples in sorted(groups.items()):
        pooled, equal = target_vectors(samples, TAXA)
        tv = sum((abs(pooled[t] - equal[t]) for t in TAXA), Fraction()) / 2
        bins.append(
            {"bin_id": bin_id, "sample_count": len(samples), "target_tv": float(tv)}
        )
        for method in scoring["methods"]:
            vector = prediction[(bin_id, method)]
            for name, target in (("pooled", pooled), ("equal_sample", equal)):
                means[method][name] += sum(
                    (abs(Fraction(str(vector[t])) - target[t]) for t in TAXA),
                    Fraction(),
                ) / len(TAXA)
    target_ids = set(metadata["all_source_sample_ids"])
    target_sources: dict[str, dict[str, Any]] = {}
    for part in manifest["surfaces"]["samples"]["parts"]:
        for row in _read_rows(repository / RELATIONAL / part["path"]):
            if row["sample_id"] in target_ids:
                if row["sample_id"] in target_sources:
                    raise ValueError("target sample owner is duplicated")
                target_sources[row["sample_id"]] = row
    if set(target_sources) != target_ids:
        raise ValueError("target sample owner is missing")
    target_thickness_missing = sum(
        row["source_thickness"] is None for row in target_sources.values()
    )
    donors = donor_thickness_inventory(
        repository, manifest, set(scoring["candidate_bin_ids"])
    )
    _verify_scoring_inputs(repository, root / "inputs", root / "frozen", FREEZE_SHA256)
    return {
        "source": "fixed Lilla Gloppsjön target counts and frozen predictions",
        "input_identities": {
            "freeze_sha256": FREEZE_SHA256,
            "predictions_sha256": scoring["frozen_predictions_sha256"],
            "relational_manifest_sha256": scoring["source_relational_manifest_sha256"],
            "training_profile_sha256": scoring["training_profile_sha256"],
        },
        "sample_count": sum(len(group) for group in groups.values()),
        "bin_count": len(bins),
        "bins": bins,
        "donor_profile": donors,
        "target_source_thickness_missing": target_thickness_missing,
        "mean_mae": {
            method: {name: float(value / len(bins)) for name, value in values.items()}
            for method, values in means.items()
        },
        "limits": (
            "Equal sample weighting is a retrospective descriptive sensitivity; "
            "neither weighting estimates time-averaged deposition or independent validation."
        ),
    }


def main() -> None:
    """Print the source-bound weighting sensitivity as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.repository), indent=2))


if __name__ == "__main__":
    main()
