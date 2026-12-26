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
        if chronology_id is not None:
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
