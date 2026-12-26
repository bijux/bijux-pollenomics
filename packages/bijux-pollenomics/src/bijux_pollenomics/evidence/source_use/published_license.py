"""Represent published licensor evidence separately from scientific review."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
import re

from .decisions import UseOutcome, UseRequest

_SHA = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class PublishedLicenseGrant:
    """A scoped licensor statement; a verifier must authenticate its evidence.

    This record does not represent an independent scientific review, original
    acquisition custody or a human signature. Its source and intended use are
    exact; a caller supplies the independently established licence conditions.
    """

    grant_id: str
    issuer: str
    policy_url: str
    policy_sha256: str
    evidence_sha256: str
    request: UseRequest
    conditions: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        if (
            any(
                not isinstance(v, str) or not v or v != v.strip()
                for v in (self.grant_id, self.issuer)
            )
            or not isinstance(self.policy_url, str)
            or not self.policy_url.startswith("https://")
            or self.policy_url != self.policy_url.strip()
            or not isinstance(self.policy_sha256, str)
            or _SHA.fullmatch(self.policy_sha256) is None
            or not isinstance(self.evidence_sha256, str)
            or _SHA.fullmatch(self.evidence_sha256) is None
            or not isinstance(self.request, UseRequest)
            or not isinstance(self.conditions, tuple)
            or any(
                not isinstance(p, tuple)
                or len(p) != 2
                or any(not isinstance(v, str) or not v or v != v.strip() for v in p)
                for p in self.conditions
            )
            or len({key for key, _ in self.conditions}) != len(self.conditions)
            or tuple(sorted(self.conditions)) != self.conditions
        ):
            raise ValueError("Published licence evidence or scope is invalid")


LicenseVerifier = Callable[[PublishedLicenseGrant], bool]


def assess_published_license(
    request: UseRequest,
    grants: Sequence[PublishedLicenseGrant],
    *,
    context: Mapping[str, str],
    verify: LicenseVerifier | None,
) -> UseOutcome:
    """Apply a verified issuer grant without asserting scientific approval."""
    if not isinstance(request, UseRequest) or not isinstance(context, Mapping):
        raise ValueError("Published licence request is invalid")
    if any(not isinstance(g, PublishedLicenseGrant) for g in grants):
        raise ValueError("Published licence records are invalid")
    if len({g.grant_id for g in grants}) != len(grants):
        raise ValueError("Published licence identities must be unique")
    matching = [g for g in grants if g.request.series == request.series]
    if not matching:
        return UseOutcome(False, "no_published_license", None)
    if len(matching) != 1:
        return UseOutcome(False, "ambiguous_published_license", None)
    grant = matching[0]
    if grant.request.source != request.source:
        return UseOutcome(False, "stale_license_source_or_evidence", grant.grant_id)
    if any(context.get(key) != value for key, value in grant.conditions):
        return UseOutcome(False, "license_conditions_not_satisfied", grant.grant_id)
    if verify is None or verify(grant) is not True:
        return UseOutcome(False, "license_authority_unverified", grant.grant_id)
    return UseOutcome(True, "verified_published_license", grant.grant_id)
