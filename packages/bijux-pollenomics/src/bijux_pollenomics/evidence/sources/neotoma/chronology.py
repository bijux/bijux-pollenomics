"""Source chronology-reference refusal shared by evidence consumers."""

from __future__ import annotations

from collections.abc import Mapping

from bijux_pollenomics.core.text import clean_optional_text


def invalid_chronology_reference(claim: Mapping[str, object]) -> bool:
    """Refuse recorded invalid or malformed source reference evidence."""
    if (
        "chronology_reference_status" in claim
        and claim["chronology_reference_status"] != "not_recorded"
    ):
        return True
    payload = claim.get("source_payload")
    if not isinstance(payload, Mapping):
        return False
    source_id = payload.get("chronologyid")
    if isinstance(source_id, (bool, Mapping, list)):
        return True
    return (
        "chronology_id" in claim
        and claim["chronology_id"] is None
        and bool(clean_optional_text(source_id))
    )
