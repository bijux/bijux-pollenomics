"""Shared physical-site withdrawal against retained Nordic support rosters.

The input files are represented retained source products. Their provenance and
physical identity are premises, not authenticated by this finite computation.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
import csv
from dataclasses import dataclass
import hashlib
import io
from itertools import combinations
import json
from pathlib import Path
import re
from typing import Any

MANIFEST_SHA256 = "43ec4aa62c1c93c0b3af0da2733706eb68a9685bd3f37b18a3041d22e7382573"
COUNTRIES = ("DK", "FI", "NO")
METHODS = ("training_mean", "nearest_site", "inverse_distance_squared", "clr_rbf_ridge")
Key = tuple[str, str, int]


@dataclass(frozen=True)
class Candidate:
    """One represented held-out site/bin and its distinct donor-site roster."""

    country: str
    site_id: str
    bin_id: int
    donors: frozenset[str]
    scored_methods: frozenset[str]


def _unique_json(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate source JSON key")
        result[key] = value
    return result


def _site(raw: str, *, allow_swedish_bare: bool = False) -> str:
    prefix = "neotoma:site:"
    if not raw.startswith(prefix) and not allow_swedish_bare:
        raise ValueError("unqualified site identity")
    suffix = raw.removeprefix(prefix)
    if re.fullmatch(r"[1-9][0-9]*", suffix) is None:
        raise ValueError("invalid represented Neotoma site identity")
    return "neotoma:site:" + suffix


def _bin(value: str) -> int:
    if re.fullmatch(r"-?(0|[1-9][0-9]*)", value) is None or value == "-0":
        raise ValueError("invalid represented bin identity")
    return int(value)


def _bins(raw: str) -> tuple[int, ...]:
    if not raw:
        return ()
    values = tuple(_bin(item) for item in raw.split(";"))
    if len(values) != len(set(values)):
        raise ValueError("duplicate bin identity")
    return values


def _csv(snapshot: bytes) -> list[dict[str, str]]:
    text = snapshot.decode("utf-8")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise ValueError("ambiguous CSV header")
    rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("malformed CSV row")
    return rows


def _snapshot(path: Path, expected: str) -> bytes:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"retained product identity differs: {path.name}")
    return raw


def retained_population(directory: Path) -> tuple[list[Candidate], dict[str, str]]:
    """Join pinned source rosters and retained scored outcomes by represented IDs."""
    manifest = json.loads(
        _snapshot(directory / "manifest.json", MANIFEST_SHA256),
        object_pairs_hook=_unique_json,
    )
    if manifest["schema_version"] != "nordic-direct-pollen-results.v1":
        raise ValueError("unexpected Nordic manifest schema")
    cohort = _csv(_snapshot(directory / "cohort.csv", manifest["cohort_sha256"]))
    training = _csv(
        _snapshot(
            directory / "training-sources.csv", manifest["training_sources_sha256"]
        )
    )
    scores = _csv(_snapshot(directory / "scores.csv", manifest["scores_sha256"]))
    predictions = _csv(
        _snapshot(directory / "predictions.csv", manifest["prediction_table_sha256"])
    )
    donor_by_fold_bin: dict[tuple[str, int], set[str]] = defaultdict(set)
    site_country: dict[str, str] = {}
    dataset_owner: dict[str, str] = {}
    for row in training:
        held, country = row["held_out_country"], row["training_country"]
        if country not in (*COUNTRIES, "SE"):
            raise ValueError("unknown donor country")
        site = _site(row["site_id"], allow_swedish_bare=country == "SE")
        if country == "SE" and row["site_id"].startswith("neotoma:site:"):
            raise ValueError("unexpected Swedish source site encoding")
        if held not in COUNTRIES or country == held:
            raise ValueError("invalid held-out donor country")
        previous = site_country.setdefault(site, country)
        if previous != country:
            raise ValueError("conflicting donor country")
        dataset_raw = row["dataset_id"]
        dataset_prefix = "neotoma:dataset:"
        if country == "SE":
            if dataset_raw.startswith(dataset_prefix):
                raise ValueError("unexpected Swedish source dataset encoding")
        elif not dataset_raw.startswith(dataset_prefix):
            raise ValueError("unqualified donor dataset")
        dataset = dataset_raw.removeprefix(dataset_prefix)
        if re.fullmatch(r"[1-9][0-9]*", dataset) is None:
            raise ValueError("invalid donor dataset")
        if dataset_owner.setdefault(dataset, site) != site:
            raise ValueError("conflicting dataset owner")
        for bin_id in _bins(row["positive_closed_taxon_bins"]):
            donor_by_fold_bin[(held, bin_id)].add(site)

    rosters: dict[Key, frozenset[str]] = {}
    for row in cohort:
        country, site = row["country"], _site(row["site_id"])
        if country not in COUNTRIES:
            raise ValueError("unknown target country")
        if site in site_country and site_country[site] != country:
            raise ValueError("target and donor country conflict")
        for bin_id in _bins(row["candidate_age_bins"]):
            key = (country, site, bin_id)
            if key in rosters:
                raise ValueError("duplicate target site/bin")
            rosters[key] = frozenset(donor_by_fold_bin[(country, bin_id)])

    def keyed(
        rows: list[dict[str, str]], scoring: bool
    ) -> dict[tuple[Key, str], dict[str, str]]:
        found: dict[tuple[Key, str], dict[str, str]] = {}
        for row in rows:
            country, site, bin_id, method = (
                row["country"],
                _site(row["target_site_id"]),
                _bin(row["bin_id"]),
                row["method"],
            )
            key = (country, site, bin_id)
            item = (key, method)
            if key not in rosters or method not in METHODS or item in found:
                raise ValueError("invalid or duplicate prediction identity")
            if row["prediction_sha256"] != manifest["prediction_sha256"][country]:
                raise ValueError("prediction source identity differs")
            if scoring and row["status"] != "scored":
                raise ValueError("unexpected retained score status")
            stated: set[str] = set()
            for value in row["training_site_ids"].split(";"):
                site_id = _site(value, allow_swedish_bare=True)
                if (
                    not value.startswith("neotoma:site:")
                    and site_country.get(site_id) != "SE"
                ):
                    raise ValueError("unqualified non-Swedish prediction donor")
                stated.add(site_id)
            if (
                len(stated) != len(row["training_site_ids"].split(";"))
                or frozenset(stated) != rosters[key]
            ):
                raise ValueError("prediction donor roster differs")
            found[item] = row
        return found

    predicted = keyed(predictions, False)
    scored = keyed(scores, True)
    if predicted.keys() != scored.keys():
        raise ValueError("prediction and scored identities differ")

    def group_site(value: str) -> str:
        if value.startswith("neotoma-site:"):
            site_id = _site(
                value.removeprefix("neotoma-site:"), allow_swedish_bare=True
            )
            if site_country.get(site_id) != "SE":
                raise ValueError("unqualified non-Swedish training group")
            return site_id
        return _site(value)

    json_predictions: set[tuple[Key, str]] = set()
    refusals: set[Key] = set()
    for country in COUNTRIES:
        raw = _snapshot(
            directory / f"predictions-{country}.json",
            manifest["prediction_sha256"][country],
        )
        document = json.loads(raw, object_pairs_hook=_unique_json)
        if (
            document.get("schema_version") != "nordic-direct-pollen-country-held-out.v1"
            or document.get("country") != country
        ):
            raise ValueError("prediction country identity differs")
        for entry in document["predictions"]:
            key = (country, _site(entry["target_site_id"]), entry["bin_id"])
            identity = (key, entry["method"])
            if (
                type(entry["bin_id"]) is not int
                or key not in rosters
                or identity in json_predictions
                or entry.get("country") != country
                or entry.get("target_pollen_counts_read") is not False
            ):
                raise ValueError("invalid or duplicate retained prediction")
            if identity not in predicted:
                raise ValueError("prediction table and country product differ")
            sites: set[str] = set()
            for value in entry["training_site_ids"]:
                site_id = _site(value, allow_swedish_bare=True)
                if (
                    not value.startswith("neotoma:site:")
                    and site_country.get(site_id) != "SE"
                ):
                    raise ValueError("unqualified non-Swedish prediction donor")
                sites.add(site_id)
            groups = entry["training_group_ids"]
            if (
                frozenset(sites) != rosters[key]
                or len(entry["training_site_ids"]) != len(sites)
                or len(groups) != len(sites)
                or len(set(groups)) != len(groups)
                or {group_site(group) for group in groups} != sites
            ):
                raise ValueError("country prediction donor roster differs")
            json_predictions.add(identity)
        for refusal in document["refused_targets"]:
            key = (country, _site(refusal["site_id"]), refusal["bin_id"])
            if (
                type(refusal["bin_id"]) is not int
                or key not in rosters
                or key in refusals
            ):
                raise ValueError("invalid or duplicate refusal")
            if (
                refusal["reason"]
                != "fewer_than_two_training_site_groups_with_positive_closed_counts"
                or len(rosters[key]) >= 2
                or {group_site(group) for group in refusal["training_groups"]}
                != rosters[key]
                or len(refusal["training_groups"]) != len(rosters[key])
            ):
                raise ValueError("refusal and donor support differ")
            refusals.add(key)
    if json_predictions != predicted.keys():
        raise ValueError("country products and prediction table differ")
    predicted_keys = {key for key, _ in predicted}
    if predicted_keys & refusals or predicted_keys | refusals != rosters.keys():
        raise ValueError("candidate outcomes do not cover the source roster")
    methods_by_key: dict[Key, set[str]] = defaultdict(set)
    for key, method in scored:
        methods_by_key[key].add(method)
    for key, roster in rosters.items():
        if len(roster) < 2 and key in methods_by_key:
            raise ValueError("scored bin lacks declared minimum donor support")
        if key in methods_by_key and methods_by_key[key] != set(METHODS):
            raise ValueError("incomplete retained method roster")
    candidates = [
        Candidate(
            country, site, bin_id, donors, frozenset(methods_by_key.get(key, set()))
        )
        for key, donors in sorted(rosters.items())
        for country, site, bin_id in (key,)
    ]
    return candidates, site_country


def summarize(
    candidates: Sequence[Candidate], withdrawn: Iterable[str]
) -> dict[str, Any]:
    """Retain each target's baseline, scoring and post-withdrawal support separately."""
    deleted = frozenset(withdrawn)
    if any(not isinstance(site, str) or not site for site in deleted):
        raise ValueError("withdrawn sites must be nonempty exact identifiers")
    observed_sites = (
        set().union(*(item.donors for item in candidates)) if candidates else set()
    )
    outcomes = []
    for item in candidates:
        before = len(item.donors) >= 2
        after = len(item.donors - deleted) >= 2
        outcomes.append(
            {
                "country": item.country,
                "site_id": item.site_id,
                "bin_id": item.bin_id,
                "initial_support": before,
                "remaining_donor_count": len(item.donors - deleted),
                "newly_unsupported": before and not after,
                "retained_scored_methods": sorted(item.scored_methods),
                "post_withdrawal_target_bin_support": "insufficient"
                if not after
                else "sufficient",
                "post_withdrawal_whole_fold": "not_evaluated",
                "post_withdrawal_methods": "not_refit",
            }
        )
    return {
        "withdrawn_sites": sorted(deleted),
        "withdrawn_not_in_rosters": sorted(deleted - observed_sites),
        "initially_eligible": sum(item["initial_support"] for item in outcomes),
        "initially_unsupported": sum(not item["initial_support"] for item in outcomes),
        "newly_unsupported": sum(item["newly_unsupported"] for item in outcomes),
        "targets": outcomes,
    }


def worst_shared_withdrawal(
    candidates: Sequence[Candidate], budget: int, *, max_sites: int = 24
) -> dict[str, Any]:
    """Exhaust a sound reduced search or explicitly return an inconclusive bound."""
    if type(budget) is not int or budget < 0 or budget > 4:
        raise ValueError("budget must be an integer from zero to four")
    if type(max_sites) is not int or max_sites < 0 or max_sites > 24:
        raise ValueError("search limit must be an integer from zero to 24")
    vulnerable = [item for item in candidates if 2 <= len(item.donors) <= budget + 1]
    relevant = (
        sorted(set().union(*(item.donors for item in vulnerable))) if vulnerable else []
    )
    if len(relevant) > max_sites:
        return {
            "budget": budget,
            "status": "inconclusive",
            "relevant_sites": len(relevant),
        }
    best = -1
    attaining: tuple[str, ...] = ()
    for size in range(min(budget, len(relevant)) + 1):
        for removed in combinations(relevant, size):
            chosen = set(removed)
            lost = sum(len(item.donors - chosen) < 2 for item in vulnerable)
            if lost > best:
                best, attaining = lost, removed
    return {
        "budget": budget,
        "status": "exact",
        "newly_unsupported": best,
        "attaining_sites": attaining,
        "relevant_sites": len(relevant),
    }
