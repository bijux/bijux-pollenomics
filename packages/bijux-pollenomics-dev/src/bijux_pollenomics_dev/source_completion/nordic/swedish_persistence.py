"""Compare older-bin observed pollen with retained Swedish spatial predictions."""

from __future__ import annotations

from collections import defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.analysis.lra_validation.metrics import (
    closed_composition,
    hellinger_distance,
    score_pollen,
)

ROOT = Path("docs/report/regions/nordic/swedish-author-target-pollen")
OUTCOMES_INPUT = "sealed-outcomes/outcomes-SE.json.gz"
PREDICTIONS_INPUT = "predictions/predictions-SE.json.gz"
METADATA_INPUT = "inputs/metadata-SE.json.gz"
TRAINING_INPUT = "inputs/training-SE.json.gz"
INPUTS = {
    OUTCOMES_INPUT: "7ab08c7c1c59158f8c6b249aca12a34c72f752f18a551b439540af7804b215c5",
    PREDICTIONS_INPUT: "d80795914f5d812bda259dc6dfe057f3690136224a85f0a741a76aaf5c50b483",
    METADATA_INPUT: "a7d8b5b1c9dc696db0b0f168bad83ff55f4447c762028d7af0947dad0d4cc770",
    TRAINING_INPUT: "de2683e4a01ab4d3aa3e8add4891ddbb487f4cc0ee650aada57ed839abecce80",
}
METHODS = ("training_mean", "nearest_site", "inverse_distance_squared")
OWNERS = {
    "13338": "neotoma-site:13338",
    "28869": "neotoma-site:28869",
    "28872": "neotoma-site:28872",
}


def _counts(value: object, axis: tuple[str, ...]) -> dict[str, int]:
    if not isinstance(value, dict):
        raise ValueError("Retained target bin must be an object")
    counts = value.get("counts")
    total = value.get("closed_nisp")
    if not isinstance(counts, dict):
        raise ValueError("Retained target taxon axis differs")
    counts = dict(counts)
    if set(counts) != set(axis):
        raise ValueError("Retained target taxon axis differs")
    if any(type(count) is not int or count < 0 for count in counts.values()):
        raise ValueError("Target counts must be nonnegative integers")
    if type(total) is not int or total != sum(counts.values()):
        raise ValueError("Retained target denominator differs")
    return counts


def compare(
    outcomes: dict[str, Any],
    prediction: dict[str, Any],
    metadata: dict[str, Any],
    *,
    checker: Path | None = None,
) -> dict[str, Any]:
    """Emit every retained target-bin disposition and matched per-method losses.

    Adjacent older bin means the next larger integer on the retained 500-year BP
    axis. Recorded bins and identities are input assumptions, not a chronology
    posterior or verification of independent prediction preprocessing.
    """
    axis = tuple(prediction.get("axis", ()))
    if (
        len(axis) != 31
        or len(set(axis)) != 31
        or any(not isinstance(t, str) or not t for t in axis)
    ):
        raise ValueError("Expected a distinct 31-taxon axis")
    if prediction.get("country") != "SE" or metadata.get("country") != "SE":
        raise ValueError("Expected Swedish retained inputs")
    sites = metadata.get("sites")
    if not isinstance(sites, list) or len(sites) != len(OWNERS):
        raise ValueError("Retained target site roster differs")
    seen_sites: set[str] = set()
    rosters: dict[str, list[str]] = {}
    for site in sites:
        site_id, group = site.get("site_id"), site.get("group_id")
        if site_id not in OWNERS or site_id in seen_sites or group != OWNERS[site_id]:
            raise ValueError("Retained site and physical-group identity differs")
        seen_sites.add(site_id)
        candidate = site.get("candidate_bin_ids")
        if (
            not isinstance(candidate, list)
            or not all(
                isinstance(value, str) and str(int(value)) == value
                for value in candidate
            )
            or len(set(candidate)) != len(candidate)
        ):
            raise ValueError("Candidate bin roster differs")
        rosters[site_id] = candidate
    if set(outcomes) != {f"SE:{site}" for site in OWNERS}:
        raise ValueError("Retained outcome site roster differs")
    predictions: dict[tuple[str, int, str], dict[str, Any]] = {}
    for row in prediction.get("predictions", ()):
        site, age_bin, method = row.get("site_id"), row.get("bin_id"), row.get("method")
        key = site, age_bin, method
        if (
            site not in OWNERS
            or type(age_bin) is not int
            or method not in METHODS
            or key in predictions
            or str(age_bin) not in rosters.get(site, ())
        ):
            raise ValueError("Prediction identity is duplicate or unsupported")
        training = row.get("training_site_ids")
        if (
            not isinstance(training, list)
            or not training
            or not all(isinstance(item, str) and item for item in training)
            or len(training) != len(set(training))
        ):
            raise ValueError("Prediction training identity is incomplete")
        if (
            row.get("target_pollen_counts_read") is not False
            or f"neotoma:site:{site}" in training
        ):
            raise ValueError("Prediction declares target leakage")
        predictions[key] = row
    validated: dict[str, dict[str, dict[str, int]]] = {}
    for owner, bins in outcomes.items():
        site = owner.removeprefix("SE:")
        if not isinstance(bins, dict) or not set(bins).issubset(rosters[site]):
            raise ValueError("Retained bin identity differs")
        validated[owner] = {
            bin_id: _counts(value, axis) for bin_id, value in bins.items()
        }

    proof_rows: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for owner, bins in sorted(validated.items()):
        site = owner.removeprefix("SE:")
        for text in sorted(rosters[site], key=int):
            younger = int(text)
            if str(younger) != text:
                raise ValueError("Retained bin is not canonical")
            target = bins.get(text)
            older = bins.get(str(younger + 1))
            available = [
                method for method in METHODS if (site, younger, method) in predictions
            ]
            record: dict[str, Any] = {
                "site_id": site,
                "group_id": OWNERS[site],
                "younger_bin": younger,
                "older_bin": younger + 1,
                "spatial_methods_available": available,
                "target_observation_status": (
                    "missing"
                    if target is None
                    else "positive_total"
                    if sum(target.values())
                    else "zero_total"
                ),
                "older_observation_status": (
                    "missing"
                    if older is None
                    else "positive_total"
                    if sum(older.values())
                    else "zero_total"
                ),
            }
            if target is None:
                record["status"] = "missing_target_bin"
            elif older is None:
                record["status"] = "missing_adjacent_older_bin"
            else:
                target_counts = target
                older_counts = older
                if not sum(target_counts.values()) or not sum(older_counts.values()):
                    record["status"] = "zero_closed_pollen_total"
                elif set(available) != set(METHODS):
                    record["status"] = "incomplete_spatial_prediction_support"
                else:
                    older_total = sum(older_counts.values())
                    candidates = {
                        "persistence": {
                            taxon: older_counts[taxon] / older_total for taxon in axis
                        }
                    }
                    candidates.update(
                        {
                            method: predictions[site, younger, method]["fractions"]
                            for method in METHODS
                        }
                    )
                    losses = {}
                    scores = {}
                    observed = {
                        taxon: count / sum(target_counts.values())
                        for taxon, count in target_counts.items()
                    }
                    for method, candidate in candidates.items():
                        represented = closed_composition(candidate)
                        value = score_pollen(represented, target_counts)
                        if value.status != "scored" or value.mae_fraction is None:
                            raise ValueError("Retained pollen score was refused")
                        losses[method] = value.mae_fraction
                        impossible_cells = sum(
                            target_counts[taxon] > 0 and represented[taxon] == 0
                            for taxon in axis
                        )
                        if (
                            bool(impossible_cells)
                            != value.zero_probability_positive_count
                        ):
                            raise ValueError(
                                "Pollen support disposition differs from scorer"
                            )
                        scores[method] = {
                            "hellinger_distance": hellinger_distance(
                                candidate, observed
                            ),
                            "count_conditioned_deviance": value.count_conditioned_deviance,
                            "zero_probability_positive_count": value.zero_probability_positive_count,
                            "zero_probability_positive_count_taxa": impossible_cells,
                        }
                    record.update(status="matched", losses=losses, score_details=scores)
                    grouped[site].append(record)
                    for method in METHODS:
                        proof_rows.append(
                            {
                                "targetSite": f"neotoma:site:{site}",
                                "olderSite": f"neotoma:site:{site}",
                                "targetBin": younger,
                                "olderBin": younger + 1,
                                "trainingSites": predictions[site, younger, method][
                                    "training_site_ids"
                                ],
                            }
                        )
            records.append(record)
    if checker is not None and proof_rows:
        checked = subprocess.run(
            [str(checker)],
            input=json.dumps({"rows": proof_rows}).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        if (checked.returncode, checked.stdout) != (
            0,
            b"persistence-separation-accepted\n",
        ):
            raise ValueError("Formal persistence separation checker refused")
    site_scores = {
        site: {
            method: sum(row["losses"][method] for row in rows) / len(rows)
            for method in ("persistence", *METHODS)
        }
        for site, rows in sorted(grouped.items())
    }
    summaries = (
        {
            method: sum(site[method] for site in site_scores.values())
            / len(site_scores)
            for method in ("persistence", *METHODS)
        }
        if site_scores
        else {}
    )
    site_hellinger = {
        site: {
            method: sum(
                row["score_details"][method]["hellinger_distance"] for row in rows
            )
            / len(rows)
            for method in ("persistence", *METHODS)
        }
        for site, rows in sorted(grouped.items())
    }
    macro_hellinger = (
        {
            method: sum(site[method] for site in site_hellinger.values())
            / len(site_hellinger)
            for method in ("persistence", *METHODS)
        }
        if site_hellinger
        else {}
    )
    support_by_site = {
        site: {
            method: {
                "matched_bins": len(grouped.get(site, ())),
                "zero_probability_positive_count_bins": sum(
                    row["score_details"][method]["zero_probability_positive_count"]
                    for row in grouped.get(site, ())
                ),
                "zero_probability_positive_count_taxon_cells": sum(
                    row["score_details"][method]["zero_probability_positive_count_taxa"]
                    for row in grouped.get(site, ())
                ),
            }
            for method in ("persistence", *METHODS)
        }
        for site in sorted(OWNERS)
    }
    return {
        "records": records,
        "formal_separation_checked": checker is not None and bool(proof_rows),
        "matched_count": sum(map(len, grouped.values())),
        "matched_by_site": {
            site: len(grouped.get(site, ())) for site in sorted(OWNERS)
        },
        "site_mae_fraction": site_scores,
        "site_macro_mae_fraction": summaries,
        "site_hellinger_distance": site_hellinger,
        "site_macro_hellinger_distance": macro_hellinger,
        "score_support_by_site": support_by_site,
        "score_scope": (
            "Matched observed-pollen subcomposition only. Positive observed counts "
            "with zero predicted probability have null deviance and zero likelihood "
            "under a literal conditional multinomial model; no smoothing is assumed."
        ),
        "site_macro_persistence_minus_spatial": {
            method: summaries["persistence"] - summaries[method] for method in METHODS
        }
        if summaries
        else {},
        "weighting": "Equal weight per site with matched bins after equal weight per matched bin within each site.",
        "uncertainty": "Not estimated: three exposed site groups do not establish independent sampling or support a generalizable interval.",
    }


def reconcile_training_rosters(
    training: dict[str, Any], prediction: dict[str, Any], metadata: dict[str, Any]
) -> dict[str, int]:
    """Bind recorded training owners and refusals to the prepared profiles."""
    if not isinstance(training, dict) or not training:
        raise ValueError("Prepared training profiles are missing")
    profiles = list(training.values())
    site_ids: list[str] = []
    for profile_key, profile in training.items():
        if not isinstance(profile, dict):
            raise ValueError("Prepared training owner is invalid")
        site = profile.get("site_id")
        group = profile.get("group_id")
        if (
            not isinstance(site, str)
            or not site.startswith("neotoma:site:")
            or not site.removeprefix("neotoma:site:").isdigit()
            or str(int(site.removeprefix("neotoma:site:")))
            != site.removeprefix("neotoma:site:")
            or group != site
            or profile.get("record_id") != f"neotoma-site:{site}"
            or profile.get("country") not in {"DK", "FI", "NO"}
            or profile_key != f"{profile.get('country')}:{site}"
            or not isinstance(profile.get("bins"), dict)
        ):
            raise ValueError("Prepared training owner is invalid")
        site_ids.append(site)
    if len(site_ids) != len(set(site_ids)):
        raise ValueError("Prepared training owner is duplicated")
    targets = {f"neotoma:site:{site}" for site in OWNERS}
    if targets.intersection(site_ids):
        raise ValueError("Prepared training includes a retained Swedish target")
    axis = tuple(prediction.get("axis", ()))
    if len(axis) != 31 or len(set(axis)) != 31:
        raise ValueError("Prepared training taxon axis differs")
    expected: dict[tuple[str, int], list[str]] = {}
    for site in metadata["sites"]:
        site_id = site["site_id"]
        for text in site["candidate_bin_ids"]:
            eligible = []
            for profile in profiles:
                entry = profile["bins"].get(text)
                if entry is not None:
                    _counts(entry, axis)
                    total = entry["closed_nisp"]
                    if total > 0:
                        eligible.append(profile["site_id"])
            expected[(site_id, int(text))] = sorted(eligible)
    seen: set[tuple[str, int, str]] = set()
    for row in prediction["predictions"]:
        key = (row["site_id"], row["bin_id"])
        identity = (*key, row["method"])
        if (
            key not in expected
            or identity in seen
            or row["method"] not in METHODS
            or len(expected[key]) < 2
            or row.get("training_site_ids") != expected[key]
        ):
            raise ValueError("Recorded prediction training roster differs")
        seen.add(identity)
    expected_predictions = {
        (*key, method)
        for key, roster in expected.items()
        if len(roster) >= 2
        for method in METHODS
    }
    if seen != expected_predictions:
        raise ValueError("Recorded prediction population differs")
    refusals: set[tuple[str, int]] = set()
    for row in prediction["refusals"]:
        key = (row["site_id"], row["bin_id"])
        if (
            key not in expected
            or key in refusals
            or len(expected[key]) >= 2
            or row.get("reason")
            != "fewer_than_two_training_site_groups_with_positive_closed_counts"
        ):
            raise ValueError("Recorded prediction refusal differs")
        refusals.add(key)
    if refusals != {key for key, roster in expected.items() if len(roster) < 2}:
        raise ValueError("Recorded prediction refusal population differs")
    return {
        "training_profiles": len(profiles),
        "prediction_rows": len(seen),
        "candidate_bins": len(expected),
        "refused_bins": len(refusals),
    }


def retained_comparison(
    repository: Path, *, checker: Path | None = None
) -> dict[str, Any]:
    """Read the exact exposed Swedish cohort and its retained spatial predictions."""
    payloads = {}
    for name, expected in INPUTS.items():
        raw = (repository / ROOT / name).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"Retained Swedish input identity differs: {name}")
        payloads[name] = json.loads(gzip.decompress(raw))
    outcomes = payloads[OUTCOMES_INPUT]
    predictions = payloads[PREDICTIONS_INPUT]
    metadata = payloads[METADATA_INPUT]
    training = payloads[TRAINING_INPUT]
    provenance = reconcile_training_rosters(training, predictions, metadata)
    result = compare(outcomes, predictions, metadata, checker=checker)
    return {
        "source_sha256": INPUTS,
        "prepared_training_roster": provenance,
        **result,
        "limitations": "Exposed retrospective observed-pollen subcomposition, not vegetation truth or independent confirmation. Site identities, age bins, source decoding and recorded predictor training claims are assumptions; no chronology posterior or uncertainty estimate is implied.",
    }


def main() -> None:
    """Print retained matched and refused bin records with source identities."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            retained_comparison(
                args.repository.resolve(),
                checker=args.checker.resolve() if args.checker else None,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
