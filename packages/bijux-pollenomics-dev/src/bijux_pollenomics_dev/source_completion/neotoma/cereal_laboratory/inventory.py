"""Retain authorized analyst and method evidence without inventing laboratory findings."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
import json
from typing import Any

from ...pollen_reconstruction.observed_profiles.historical_policy import (
    classify_occurrences as classify_occurrences,
)
from ...swedish_source_use.purposes import LABORATORY_EVIDENCE

OWNER_FIELDS = ("dataset_id", "site_id", "collection_unit_id", "country_code")
UNASSESSED_CLASSES = (
    "identification_criteria",
    "laboratory",
    "batch",
    "preparation",
    "damaged_grains",
    "indeterminate_grains",
    "images",
    "slides",
    "blanks",
    "repeat_readings",
)
PREPARATION_NOTES = {
    "neotoma:dataset:4403": "e62b3642c513af439724ec6299cca6262855977b7e618c55b2bc807ac934c3fd",
}


def _unique(rows: list[dict[str, Any]], field: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row.get(field)
        if not isinstance(key, str) or not key or key in result:
            raise ValueError(f"Missing or repeated {field}")
        result[key] = row
    return result


def _analyst(sample: Mapping[str, Any], permitted: bool) -> tuple[str, str | None]:
    raw = sample.get("source_sample_support")
    if raw is None:
        return (
            "source_use_unresolved" if not permitted else "support_unavailable",
            None,
        )
    if not permitted or not isinstance(raw, str):
        raise ValueError("Sample support lacks metadata authority")
    fields = json.loads(raw)
    if not isinstance(fields, dict) or "sampleanalyst" not in fields:
        raise ValueError("Authorized sample support lacks analyst field")
    field = fields["sampleanalyst"]
    if (
        not isinstance(field, dict)
        or set(field) != {"present", "value"}
        or type(field["present"]) is not bool
    ):
        raise ValueError("Analyst field has invalid presence state")
    value = field["value"]
    if not field["present"]:
        if value is not None:
            raise ValueError("Omitted analyst field carries a value")
        return "omitted", None
    if value is None:
        return "null", None
    if not isinstance(value, list):
        raise ValueError("Analyst field is not a source person list")
    if not value:
        return "empty", None
    if any(not isinstance(item, dict) for item in value):
        raise ValueError("Analyst list contains an invalid person")
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    return "reported_source_analyst", sha256(encoded).hexdigest()


def build_inventory(
    product: dict[str, Any], targets: dict[tuple[int, str, str], str]
) -> dict[str, Any]:
    """Account for all registered owners and source-qualified single-grain leads.

    A historical label or source analyst is not an identification criterion, a
    laboratory identity, a reporting-completeness decision or a chronology.
    The caller must obtain the product within the named authorized transaction.
    """
    if product["source_use"]["purpose"] != LABORATORY_EVIDENCE:
        raise ValueError("Laboratory evidence requires its own source-use purpose")
    datasets = _unique(product["denominator_constraints"], "dataset_id")
    samples = _unique(product["samples"], "sample_id")
    observations = _unique(product["observations"], "observation_id")
    counts = product["counts"]
    if (len(datasets), len(samples), len(observations)) != (
        counts["datasets"],
        counts["samples"],
        counts["observations"],
    ):
        raise ValueError("Laboratory source population does not reconcile")
    for sample in samples.values():
        dataset = datasets.get(sample["dataset_id"])
        if dataset is None or any(sample[key] != dataset[key] for key in OWNER_FIELDS):
            raise ValueError("Sample differs from its dataset owner")
    for row in observations.values():
        sample_owner = samples.get(row["sample_id"])
        if sample_owner is None or any(
            row[key] != sample_owner[key] for key in OWNER_FIELDS
        ):
            raise ValueError("Observation differs from its sample owner")
        if row["source_use_status"] != sample_owner["source_use_status"]:
            raise ValueError("Observation source use differs from its sample")
    dataset_rows = []
    for owner in sorted(datasets.values(), key=lambda x: x["dataset_id"]):
        if owner["metadata_use_status"] not in {"permitted", "unresolved"}:
            raise ValueError("Invalid dataset metadata-use disposition")
        permitted = owner["metadata_use_status"] == "permitted"
        notes = owner.get("source_notes")
        if not permitted and notes is not None:
            raise ValueError("Method note lacks metadata authority")
        if notes is not None and not isinstance(notes, str):
            raise ValueError("Method note is not source text")
        note_digest = sha256(notes.encode()).hexdigest() if notes is not None else None
        reported_preparation = (
            permitted
            and note_digest is not None
            and note_digest == PREPARATION_NOTES.get(owner["dataset_id"])
        )
        laboratory = dict.fromkeys(
            UNASSESSED_CLASSES, "unestablished_in_assessed_projection"
        )
        if reported_preparation:
            laboratory["preparation"] = "source_reported_unverified"
        dataset_rows.append(
            {
                **{key: owner[key] for key in OWNER_FIELDS},
                "metadata_use_status": owner["metadata_use_status"],
                "source_dataset_note": notes if permitted else None,
                "dataset_note_review": "unreviewed_source_text"
                if notes
                else "no_text_exposed_in_assessed_projection"
                if permitted
                else "source_use_unresolved",
                "source_backcalculation_sum": owner.get("source_backcalculation_sum")
                if permitted
                else None,
                "source_backcalculation_scope": owner.get(
                    "source_backcalculation_scope"
                )
                if permitted
                else None,
                "source_digitized_status": owner.get("digitized_status")
                if permitted
                else None,
                "source_note_review_status": owner.get("note_review_status")
                if permitted
                else None,
                "original_counting_effort": None,
                "laboratory_evidence": laboratory,
                "source_preparation": {
                    "method": "acetolysis",
                    "source_note_sha256": note_digest,
                    "scope": "source_reported_not_independent_validation",
                }
                if reported_preparation
                else None,
            }
        )
    sample_rows = []
    for sample in sorted(samples.values(), key=lambda x: x["sample_id"]):
        owner = datasets[sample["dataset_id"]]
        status, token = _analyst(sample, owner["metadata_use_status"] == "permitted")
        sample_rows.append(
            {
                **{key: sample[key] for key in (*OWNER_FIELDS, "sample_id")},
                "count_use_status": sample["source_use_status"],
                "analyst_status": status,
                "source_analyst_digest": token,
                "analyst_interpretation": "source_analyst_not_a_laboratory_or_batch_identity",
                "preservation_status": "unestablished_in_assessed_projection",
            }
        )
    leads = []
    seen: set[str] = set()
    for item in classify_occurrences(product, targets):
        identity = item.get("observation_id")
        if not isinstance(identity, str):
            raise ValueError("Historical lead has no source identity")
        original = observations.get(identity)
        if (
            original is None
            or identity in seen
            or any(item.get(key) != value for key, value in original.items())
        ):
            raise ValueError("Historical lead differs from its source observation")
        seen.add(identity)
        if (
            item.get("historical_status") != "reported_positive"
            or type(item.get("historical_count")) is not int
            or item.get("historical_count") != 1
        ):
            continue
        if (
            original["source_use_status"] != "permitted"
            or original.get("reader_count_status") != "count_candidate"
        ):
            raise ValueError("Single-grain lead lacks authorized source count")
        leads.append(
            {
                **{
                    key: original[key]
                    for key in (*OWNER_FIELDS, "sample_id", "observation_id")
                },
                "source_taxon_id": original["source_taxon_id"],
                "source_reported_name": original["source_reported_name"],
                "historical_lookup": item["historical_lookup"],
                "reported_count": 1,
                "interpretation": "one_source_row_not_total_cereal_count_or_identification_validation",
                "identification_comparison": "withheld_identification_and_reference_material_unestablished_in_assessed_projection",
                "preservation_comparison": "withheld_preservation_metadata_not_assessed",
                "chronology_comparison": "not_assessed_in_count_inventory",
            }
        )
    return {
        "schema_version": "swedish-cereal-laboratory-inventory.v1",
        "datasets": dataset_rows,
        "samples": sample_rows,
        "single_grain_source_leads": leads,
        "scope": "private_source_labels_and_method_metadata_not_laboratory_or_chronology_admission",
    }
