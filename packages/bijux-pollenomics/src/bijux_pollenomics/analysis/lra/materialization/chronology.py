"""Retain every sample chronology alternative without choosing an LRA age."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
    optional_source_id,
)

from .models import SourceRow

OWNERSHIP_FIELDS = (
    "sample_id",
    "dataset_id",
    "collection_unit_id",
    "site_id",
    "country_code",
)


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
        model_status = "not_checked"
        if models is not None:
            model = (
                models.get(chronology_id) if isinstance(chronology_id, str) else None
            )
            if model is None:
                model_status = "model_unavailable"
            elif any(
                model.payload().get(field) != sample.get(field)
                for field in ("collection_unit_id", "site_id", "country_code")
            ):
                model_status = "model_owner_conflict"
                mismatches.append("chronology_model_owner")
            else:
                model_status = "matching_retained_model"
        projected.append(
            {
                "source_locator": source.locator(),
                "source_claim": claim,
                "ownership_mismatches": sorted(mismatches),
                "chronology_model_status": model_status,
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
