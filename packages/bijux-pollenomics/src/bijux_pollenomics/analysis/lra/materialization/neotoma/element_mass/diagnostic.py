"""Inspect exact native element labels within an existing candidate-mass row."""

from __future__ import annotations

from collections import Counter
import json
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.variables import (
    unit_family,
)
from bijux_pollenomics.core.text import clean_optional_text

from ...counts import assess_count
from ...models import canonical_bytes
from ..candidate_mass import _add, _totals, _unit_key, _units
from ..series import source_element_status


def inspect_sample_element_mass(
    sample: dict[str, Any], records: list[dict[str, Any]]
) -> dict[str, Any]:
    """Refine existing accounting records; caller must bind both inputs to one authority.

    This reconciliation does not validate acquisition, materialization, chronology,
    screen completeness, or the supplied accounting records' authenticity.
    """
    sample_id = sample.get("sample_id")
    if (
        not isinstance(sample_id, str)
        or not sample_id
        or not isinstance(sample.get("country_code"), str)
        or not sample["country_code"]
        or sample.get("lra_admission_status") != "refused"
        or sample.get("known_compatible_pollen_denominator_status") != "not_evaluated"
    ):
        raise ValueError("A refused candidate-mass sample is required")
    counts: Counter[str] = Counter()
    units: dict[str, Counter[str]] = {}
    groups: dict[bytes, dict[str, Any]] = {}
    variables: dict[tuple[str, str], list[str]] = {}
    locators: set[bytes] = set()
    observation_ids: set[str] = set()
    refusals = []
    statuses: Counter[str] = Counter()
    unsupported_units = False
    inconsistent_source_counts = False
    for record in records:
        observation = record["source_observation"]
        if (
            not isinstance(observation, dict)
            or observation.get("sample_id") != sample_id
            or observation.get("country_code") != sample["country_code"]
            or record.get("selected") is not True
        ):
            raise ValueError("Observation is not selected for this sample")
        identity = observation.get("observation_id")
        variable = observation.get("variable_id")
        locator = record.get("source_locator")
        if (
            not isinstance(identity, str)
            or not identity
            or not isinstance(variable, str)
            or not variable
            or not isinstance(locator, dict)
        ):
            raise ValueError("Observation identity, variable and locator are required")
        locator_key = canonical_bytes(locator)
        if identity in observation_ids or locator_key in locators:
            raise ValueError("Repeated observation identity or locator")
        observation_ids.add(identity)
        locators.add(locator_key)
        unit_key = _unit_key(observation.get("source_unit"))
        variables.setdefault((variable, unit_key), []).append(identity)
        status = record.get("count_status")
        if status not in ("count_candidate", "refused"):
            raise ValueError("Unknown count status")
        if status == "count_candidate" and record.get("count_reason_codes") != []:
            raise ValueError("Count candidate must not have refusal reasons")
        assessment = assess_count(observation)
        if unit_family(clean_optional_text(observation.get("source_unit"))) != "count":
            unsupported_units = True
        if assessment.reason in {
            "inconsistent_source_projection",
            "inconsistent_unit_family",
        }:
            inconsistent_source_counts = True
        if status == "count_candidate" and (
            assessment.status != "count_candidate"
            or type(record.get("typed_count")) is not int
            or record["typed_count"] != assessment.exact_count
        ):
            raise ValueError("Candidate count or unit conflicts with source assessment")
        _add(counts, units, record)
        if status == "refused":
            reasons = record.get("count_reason_codes")
            if (
                record.get("typed_count") is not None
                or not isinstance(reasons, list)
                or not reasons
                or any(not isinstance(reason, str) or not reason for reason in reasons)
            ):
                raise ValueError("Refusal must retain its reasons and no typed count")
            refusals.append(
                {
                    "observation_id": identity,
                    "variable_id": variable,
                    "source_locator": locator,
                    "reason_codes": reasons,
                    "source_count_recheck_reason": assessment.reason,
                    "source_observation": observation,
                }
            )
            continue
        label_status = source_element_status(
            observation.get("source_element"), observation.get("source_element_type")
        )
        statuses[label_status] += 1
        label = {
            "source_unit": observation.get("source_unit"),
            "source_element_present": "source_element" in observation,
            "source_element": observation.get("source_element"),
            "source_element_type_present": "source_element_type" in observation,
            "source_element_type": observation.get("source_element_type"),
            "source_label_status": label_status,
        }
        key = canonical_bytes(label)
        group = groups.setdefault(
            key,
            {
                **label,
                "observations": 0,
                "exact_sum": 0,
                "observed_zeros": 0,
                "observation_ids": [],
            },
        )
        count = record["typed_count"]
        group["observations"] += 1
        group["exact_sum"] += count
        group["observed_zeros"] += count == 0
        group["observation_ids"].append(identity)
    totals = _totals(counts)
    if any(sample.get(key) != value for key, value in totals.items()) or sample.get(
        "source_unit_partitions"
    ) != _units(units):
        raise ValueError("Records do not reconcile to candidate-mass sample")
    duplicates = [
        {
            "variable_id": variable,
            "source_unit": json.loads(unit),
            "observation_ids": sorted(ids),
        }
        for (variable, unit), ids in sorted(variables.items())
        if len(ids) > 1
    ]
    holds = []
    if refusals:
        holds.append("refused_observations")
    if unsupported_units:
        holds.append("unsupported_source_unit")
    if inconsistent_source_counts:
        holds.append("inconsistent_source_count_projection")
    if duplicates:
        holds.append("duplicate_variable_unit_groups")
    if len(units) > 1:
        holds.append("mixed_exact_count_units")
    if any(
        status in statuses
        for status in (
            "source_element_missing",
            "source_element_type_missing",
            "source_element_labels_disagree",
        )
    ):
        holds.append("unresolved_source_element_labels")
    partitions = [groups[key] for key in sorted(groups)]
    for group in partitions:
        group["observation_ids"].sort()
    return {
        "schema_version": "neotoma-sample-element-mass-diagnostic.v1",
        "sample_id": sample_id,
        "candidate_observations": counts["count_candidate_observations"],
        "refused_observations": counts["refused_count_observations"],
        "partitions": partitions,
        "refusals": sorted(refusals, key=lambda item: item["observation_id"]),
        "duplicate_variable_unit_groups": duplicates,
        "hold_reasons": holds,
        "pollen_denominator_status": "not_admitted",
        "lra_admission_status": "refused",
        "scope": "Diagnostic refinement of caller-supplied accounting and candidate-mass records; input authenticity, acquisition, chronology and denominator admission are not established.",
    }
