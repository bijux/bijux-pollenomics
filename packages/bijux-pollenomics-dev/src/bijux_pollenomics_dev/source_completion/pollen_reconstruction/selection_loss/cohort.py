"""Reconcile source owners before grouping the same initial roster at each stage."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .source import Evidence

_SCREEN = "necessary_candidate"
_NATIONAL = {
    "native_depth": "native_depth_observations",
    "dated_observation": "observed_window_profile",
    "regional": "regional_reveals",
    "local": "local_love",
}
_STAGES = (
    "registered",
    "native_depth",
    "preliminary_screen",
    "historical_endpoint_pair",
    "both_positive_sensitivity",
    "parameter_review",
    "dated_observation",
    "regional",
    "local",
)
_LATITUDES = (
    "south of 55 degrees north",
    "[55,58) degrees north",
    "[58,61) degrees north",
    "[61,64) degrees north",
    "[64,67) degrees north",
    "at or north of 67 degrees north",
    "unresolved",
)


@dataclass(frozen=True)
class Review:
    """Private stratum table and source-site witnesses behind its balances."""

    rows: list[dict[str, Any]]
    details: dict[str, Any]


def _index(rows: Iterable[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    result = {}
    for row in rows:
        value = row[key]
        if not isinstance(value, str) or not value or value in result:
            raise ValueError(f"Invalid or repeated selection owner: {key}")
        result[value] = row
    return result


def _owners(
    evidence: Evidence,
) -> tuple[
    dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]
]:
    by_kind: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in evidence.register:
        by_kind[row["entity_kind"]].append(row)
    sites = _index(by_kind["site"], "site_id")
    units = _index(by_kind["collection_unit"], "collection_unit_id")
    datasets = _index(by_kind["dataset"], "dataset_id")
    samples = _index(by_kind["sample"], "sample_id")
    profiles = _index(evidence.profiles, "site_id")
    contexts = _index(evidence.contexts, "source_record_id")
    if sites.keys() != profiles.keys() or units.keys() != contexts.keys():
        raise ValueError(
            "Source profile and context rosters must cover their own register owners"
        )
    for key, unit in units.items():
        role = contexts[key]
        if unit["site_id"] not in sites or role["source_site_id"] != unit["site_id"]:
            raise ValueError("Depositional role names a different native site and unit")
    for row in (*datasets.values(), *samples.values()):
        site, unit, dataset = (
            row["site_id"],
            row["collection_unit_id"],
            row["dataset_id"],
        )
        parents = (sites.get(site), units.get(unit), datasets.get(dataset))
        if any(parent is None or parent["site_id"] != site for parent in parents):
            raise ValueError(
                "Register native sample, dataset and collection-unit hierarchy differs"
            )
        if (
            datasets[dataset]["collection_unit_id"] != unit
            or row["country_code"] != sites[site]["country_code"]
        ):
            raise ValueError(
                "Register row crosses its collection-unit or country owner"
            )
    return sites, datasets, samples


def _request_groups(
    rows: list[dict[str, Any]],
    sites: dict[str, dict[str, Any]],
    datasets: dict[str, dict[str, Any]],
) -> dict[str, dict[str, list[dict[str, Any]]]]:
    requests = _index(rows, "request_id")
    groups: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in requests.values():
        site, cases = row["entity_id"].split("/", 1)[0], row["method"]
        if site not in sites:
            raise ValueError("National request names a site outside the register")
        if row["entity_kind"] == "native_dataset_profile":
            dataset_id = "neotoma:" + row["entity_id"].rsplit("/", 1)[-1]
            dataset = datasets.get(dataset_id)
            if (
                dataset is None
                or dataset["site_id"] != site
                or row["entity_id"]
                != f"{site}/{dataset['collection_unit_id'].removeprefix('neotoma:')}/{dataset_id.removeprefix('neotoma:')}"
            ):
                raise ValueError(
                    "National component request names a foreign native dataset parent"
                )
        elif row["entity_kind"] != "site" or row["entity_id"] != site:
            raise ValueError("National request lacks a supported source owner")
        groups[site][cases].append(row)
    return groups


def _stage(state: str, retained_samples: int | None, reason: str) -> dict[str, Any]:
    return {"status": state, "retained_samples": retained_samples, "reason": reason}


def _national_stage(
    rows: list[dict[str, Any]], before: int, method: str
) -> dict[str, Any]:
    statuses = Counter(row["execution"] for row in rows)
    if not rows:
        result = _stage("unavailable", None, "no_requested_component_for_this_owner")
    elif statuses["valid"]:
        result = _stage(
            "retained",
            before if method == "native_depth" else None,
            "valid_request_outcome",
        )
    elif statuses["technical_failure"] or statuses["diagnosed_infeasible"]:
        result = _stage(
            "attempted_unsuccessful", None, "actual_failure_or_infeasibility"
        )
    elif statuses["not_attempted"] == len(rows):
        result = _stage("not_attempted", None, "no_scientific_execution_recorded")
    else:
        result = _stage("unavailable", None, "no_valid_classified_execution")
    result["request_states"] = dict(sorted(statuses.items()))
    result["request_reasons"] = dict(
        sorted(Counter(row["primary_reason"] for row in rows).items())
    )
    return result


def _endpoint_membership(
    evidence: Evidence,
    samples: dict[str, dict[str, Any]],
    sites: dict[str, dict[str, Any]],
) -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, dict[str, Any]]]:
    endpoint_status = _index(evidence.endpoint_status, "site_id")
    if endpoint_status.keys() != sites.keys():
        raise ValueError(
            "Historical endpoint review must retain the full original site roster"
        )
    owner_samples: dict[str, set[str]] = defaultdict(set)
    both_positive: dict[str, set[str]] = defaultdict(set)
    available: Counter[str] = Counter()
    seen_profiles = set()
    for pair in evidence.pairs:
        site, dataset, chronology = (
            pair[key] for key in ("site_id", "dataset_id", "chronology_id")
        )
        key = (site, dataset, chronology)
        if site not in sites or key in seen_profiles:
            raise ValueError("Historical endpoint pair repeats or names a foreign site")
        seen_profiles.add(key)
        for endpoint in (pair["younger"], pair["older"]):
            roster = endpoint["sample_ids"]
            if not roster or len(set(roster)) != len(roster):
                raise ValueError(
                    "Historical endpoint pair lacks distinct sample support"
                )
            for sample_id in roster:
                sample = samples.get(sample_id)
                if (
                    sample is None
                    or sample["site_id"] != site
                    or sample["dataset_id"] != dataset
                ):
                    raise ValueError(
                        "Historical endpoint sample crosses its native source owner"
                    )
                owner_samples[site].add(sample_id)
                if pair["pattern"] == "both":
                    both_positive[site].add(sample_id)
        available[site] += 1
    if any(
        row["profile_pair_count"] != available[site]
        for site, row in endpoint_status.items()
    ):
        raise ValueError("Historical endpoint review and pair census disagree")
    return owner_samples, both_positive, endpoint_status


def _site_records(evidence: Evidence) -> list[dict[str, Any]]:
    sites, datasets, samples = _owners(evidence)
    grouped_samples: dict[str, list[dict[str, Any]]] = defaultdict(list)
    contexts: dict[str, set[str]] = defaultdict(set)
    for row in samples.values():
        grouped_samples[row["site_id"]].append(row)
    for item in evidence.contexts:
        contexts[item["source_site_id"]].add(item["context_class"])
    profiles = _index(evidence.profiles, "site_id")
    requests = _request_groups(evidence.requests, sites, datasets)
    pairs, both_positive, endpoints = _endpoint_membership(evidence, samples, sites)
    result = []
    for site, owner in sorted(sites.items()):
        native = grouped_samples[site]
        total = len(native)
        if profiles[site]["sample_count"] != total:
            raise ValueError(
                "Authorized observations and the register disagree on the sample roster"
            )
        screen = sum(row["screen_status"] == _SCREEN for row in native)
        endpoint_status = endpoints[site]["pattern"]
        pair_count = len(pairs.get(site, ()))
        if owner["country_code"] == "UNASSIGNED":
            pair_state = _stage(
                "unavailable", None, "outside_sweden_assigned_endpoint_scope"
            )
        elif endpoint_status == "unresolved_source_use":
            pair_state = _stage("unavailable", None, endpoint_status)
        elif pair_count:
            pair_state = _stage("retained", pair_count, endpoint_status)
        else:
            pair_state = _stage("excluded", 0, "no_same_source_model_endpoint_pair")
        if pair_state["status"] == "retained":
            positive_count = len(both_positive.get(site, ()))
            both = _stage(
                "retained" if positive_count else "excluded",
                positive_count,
                "same_source_model_both_positive_mask"
                if positive_count
                else "paired_site_excluded_by_both_positive_mask",
            )
        else:
            both = pair_state
        stages = {
            "registered": _stage("retained", total, "native_register_membership"),
            **{
                stage: _national_stage(
                    requests[site].get(method, []),
                    profiles[site]["depth_sample_count"],
                    stage,
                )
                for stage, method in _NATIONAL.items()
            },
            "preliminary_screen": _stage(
                "retained" if screen else "excluded",
                screen,
                "retained_necessary_source_screen",
            ),
            "historical_endpoint_pair": pair_state,
            "both_positive_sensitivity": both,
            "parameter_review": _stage(
                "unavailable", None, "no_national_same_roster_parameter_assessment"
            ),
        }
        latitude = profiles[site]["latitude_band"]
        result.append(
            {
                "site_id": site,
                "country_status": owner["country_code"],
                "latitude_band": latitude if latitude in _LATITUDES else "unresolved",
                "depositional_context": next(iter(contexts[site]))
                if len(contexts[site]) == 1
                else "mixed_or_unresolved",
                "sample_count": total,
                "stages": stages,
            }
        )
    return result


def _strata(
    sites: list[dict[str, Any]],
) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
    strata: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for country in {site["country_status"] for site in sites}:
        strata[country, "latitude_band", "unresolved"] = []
    for site in sites:
        country, region, environment = (
            site[key]
            for key in ("country_status", "latitude_band", "depositional_context")
        )
        for dimension, value in (
            ("source_frame", "all_registered"),
            ("latitude_band", region),
            ("depositional_context", environment),
            ("latitude_and_context", f"{region} / {environment}"),
            ("count_effort", "unavailable_original_count_effort"),
        ):
            strata[(country, dimension, value)].append(site)
    return strata


def derive(evidence: Evidence) -> Review:
    """Summarize every transition against its original site and sample denominator."""
    sites = _site_records(evidence)
    rows = []
    for (country, axis, name), members in sorted(_strata(sites).items()):
        for stage in _STAGES:
            outcomes = [site["stages"][stage] for site in members]
            status = Counter(row["status"] for row in outcomes)
            supported: list[int] = [
                row["retained_samples"]
                for row in outcomes
                if row["retained_samples"] is not None
            ]
            request_states: Counter[str] = Counter()
            request_reasons: Counter[str] = Counter()
            for outcome in outcomes:
                request_states.update(outcome.get("request_states", {}))
                request_reasons.update(outcome.get("request_reasons", {}))
            rows.append(
                {
                    "country_status": country,
                    "stratum_axis": axis,
                    "stratum": name,
                    "stage": stage,
                    "initial_sites": len(members),
                    "initial_samples": sum(site["sample_count"] for site in members),
                    "retained_sites": status["retained"],
                    "excluded_sites": status["excluded"],
                    "unavailable_sites": status["unavailable"],
                    "not_attempted_sites": status["not_attempted"],
                    "attempted_unsuccessful_sites": status["attempted_unsuccessful"],
                    "retained_samples": sum(supported)
                    if len(supported) == len(outcomes) and outcomes
                    else None,
                    "site_reasons": dict(
                        sorted(Counter(row["reason"] for row in outcomes).items())
                    ),
                    "request_states": dict(sorted(request_states.items())),
                    "request_reasons": dict(sorted(request_reasons.items())),
                }
            )
    return Review(
        rows,
        {
            "identity": evidence.identity,
            "source_site_evidence": sites,
            "scope": "Private registered source-site attrition; no sampling weights, national area estimate or model admission.",
        },
    )
