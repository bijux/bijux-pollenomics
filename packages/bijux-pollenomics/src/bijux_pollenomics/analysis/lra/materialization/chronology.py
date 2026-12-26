"""Retain every sample chronology alternative without choosing an LRA age."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
)
from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
    optional_source_id,
)

from bijux_pollenomics.core.text import clean_optional_text

from .models import SourceRow

OWNERSHIP_FIELDS = (
    "sample_id",
    "dataset_id",
    "collection_unit_id",
    "site_id",
    "country_code",
)


def chronology_model_status(
    sample: Mapping[str, object],
    claim: Mapping[str, object],
    models: Mapping[str, SourceRow],
) -> str:
    """Check retained model identity and owner without selecting a chronology."""
    identity = claim.get("chronology_id")
    model = models.get(identity) if isinstance(identity, str) else None
    if model is None:
        return "model_unavailable"
    row = model.payload()
    payload = row.get("source_payload")
    claimed = claim.get("source_payload")
    model_native = optional_source_id(row.get("source_chronology_id"))
    payload_native = (
        optional_source_id(payload.get("chronologyid"))
        if isinstance(payload, Mapping)
        else None
    )
    claim_native = (
        optional_source_id(claimed.get("chronologyid"))
        if isinstance(claimed, Mapping)
        else None
    )
    if (
        row.get("chronology_id") != identity
        or model_native is None
        or model_native != payload_native
        or model_native != claim_native
    ):
        return "model_identity_conflict"
    if any(
        row.get(field) != sample.get(field)
        for field in ("collection_unit_id", "site_id", "country_code")
    ):
        return "model_owner_conflict"
    return "matching_retained_model"


def chronology_projection(
    sample: Mapping[str, object],
    claims: Sequence[SourceRow],
    *,
    models: Mapping[str, SourceRow] | None = None,
) -> dict[str, object]:
    """Keep source claims and check any present chronology's owner and identity.

    An absent chronology model remains unresolved; it does not imply that an
    age or its model has been approved for reconstruction.
    """
    projected = []
    for source in claims:
        claim = source.payload()
        mismatches = [
            field
            for field in OWNERSHIP_FIELDS[1:]
            if claim.get(field) != sample.get(field)
        ]
        if (
            claim.get("subject_id") != sample.get("sample_id")
            or claim.get("subject_type") != "sample"
        ):
            mismatches.append("subject_id")
        chronology_id = claim.get("chronology_id")
        if claim.get("chronology_reference_status") == "invalid_source_reference":
            mismatches.append("chronology_id")
        elif chronology_id is not None:
            unit = sample.get("collection_unit_id")
            payload = claim.get("source_payload")
            native_id = (
                optional_source_id(payload.get("chronologyid"))
                if isinstance(payload, Mapping)
                else None
            )
            prefix = "neotoma:collection-unit:"
            if (
                not isinstance(unit, str)
                or not unit.startswith(prefix)
                or not unit.removeprefix(prefix)
                or native_id is None
                or chronology_id
                != f"neotoma:chronology:{unit.removeprefix(prefix)}:{native_id}"
            ):
                mismatches.append("chronology_id")
        payload = claim.get("source_payload")
        if isinstance(payload, Mapping):
            temporal = age_temporal_posture(payload)
            expected = {
                "source_age_type": payload.get("agetype"),
                "source_age_unit": "year"
                if "year" in clean_optional_text(payload.get("agetype")).casefold()
                else None,
                "source_age_value": payload.get("age"),
                "source_age_younger": payload.get("ageyounger"),
                "source_age_older": payload.get("ageolder"),
                **{
                    field: temporal[field]
                    for field in (
                        "calibration_status",
                        "comparability_status",
                        "younger_bp",
                        "older_bp",
                    )
                },
                "admission_reason": temporal["reason_code"],
                "refusal_reason": temporal["reason_code"]
                if temporal["comparability_status"] == "refused"
                else None,
            }
            if any(
                type(claim.get(key)) is not type(value) or claim.get(key) != value
                for key, value in expected.items()
            ):
                mismatches.append("age_source_projection")
        else:
            mismatches.append("age_source_projection")
        if models is not None:
            status = chronology_model_status(sample, claim, models)
            if status in {"model_owner_conflict", "model_identity_conflict"}:
                mismatches.append(status)
        projected.append(
            {
                "source_locator": source.locator(),
                "source_claim": claim,
                "ownership_mismatches": sorted(mismatches),
            }
        )
    return {
        "claims": projected,
        "claim_count": len(projected),
        "selected_claim_id": None,
        "lra_age_status": "not_admitted",
        "reason_codes": ["lra_chronology_decision_not_supplied"]
        + ([] if projected else ["sample_has_no_age_claims"]),
    }
