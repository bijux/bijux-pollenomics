"""Date-claim envelopes and gaps for AADR sample reconciliation."""

from __future__ import annotations

from bijux_pollenomics.adna.domain.models.samples import (
    AdnaSampleRecord,
    AdnaSourceDateClaim,
)


def merge_sample_time_interval(
    left: AdnaSampleRecord, right: AdnaSampleRecord
) -> tuple[int, int] | None:
    """Return the display envelope for admitted source intervals."""
    if left.chronology.refusal_reason_code or right.chronology.refusal_reason_code:
        return None
    return date_envelope(left.source_date_claims() + right.source_date_claims())


def date_envelope(claims: tuple[AdnaSourceDateClaim, ...]) -> tuple[int, int] | None:
    """Return the bounds enclosing all admitted components."""
    if not claims:
        return None
    return (
        min(claim.younger_bp for claim in claims),
        max(claim.older_bp for claim in claims),
    )


def has_date_gap(claims: tuple[AdnaSourceDateClaim, ...]) -> bool:
    """Determine whether the ordered closed intervals leave unsupported time."""
    older_bp = -1
    for index, claim in enumerate(claims):
        if index and claim.younger_bp > older_bp:
            return True
        older_bp = max(older_bp, claim.older_bp)
    return False
