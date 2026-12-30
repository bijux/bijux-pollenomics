"""Reconcile source assertions about repeated AADR samples."""

from __future__ import annotations

from dataclasses import replace

from bijux_pollenomics.adna.domain.locality import build_locality_identity
from bijux_pollenomics.adna.domain.models import AdnaLocalityIdentity, AdnaSampleRecord


def reconcile_sample_claims(
    existing: AdnaSampleRecord, sample: AdnaSampleRecord
) -> tuple[str, str | None, str | None, AdnaLocalityIdentity]:
    """Keep asserted ownership and the display locality bound to their source."""
    master_id = _reconcile_asserted_text(
        existing.master_id, sample.master_id, "master IDs"
    )
    left_locality = existing.locality_identity.locality_text
    right_locality = sample.locality_identity.locality_text
    locality = _reconcile_asserted_text(left_locality, right_locality, "localities")
    locality_owner = sample if locality and not left_locality else existing
    political_entity = _reconcile_asserted_text(
        existing.political_entity or "",
        sample.political_entity or "",
        "political entities",
    )
    locality_identity = locality_owner.locality_identity
    if political_entity != (locality_owner.political_entity or ""):
        locality_identity = replace(
            build_locality_identity(
                species_name=locality_owner.species_latin_name,
                source_family=locality_owner.source_family,
                locality_text=locality_owner.locality or "",
                political_entity=political_entity,
                latitude_text=locality_owner.latitude_text,
                longitude_text=locality_owner.longitude_text,
            ),
            locality_text=locality,
        )
    return (
        master_id,
        locality_owner.locality,
        political_entity or locality_owner.political_entity,
        locality_identity,
    )


def _reconcile_asserted_text(left: str, right: str, claim: str) -> str:
    if left and right and left != right:
        raise ValueError(f"AADR sample has conflicting {claim}")
    return left or right
