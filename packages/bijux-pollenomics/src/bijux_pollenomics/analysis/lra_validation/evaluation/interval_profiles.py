"""Distinguish common interval policy identity from a row's result identity."""

from __future__ import annotations

import re

AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE = (
    "pollenomics-authenticated-conditional-predictive-observation.v1"
)
AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE = (
    "pollenomics-authenticated-spatial-block-conditional-observation.v1"
)
_AUTHENTICATED_PROFILES = frozenset(
    {
        AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE,
        AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE,
    }
)
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def authenticated_common_profile(policy: object) -> tuple[str, str] | None:
    """Parse only the common identity of an authenticated ledger profile."""
    if not isinstance(policy, str):
        return None
    parts = policy.split(":")
    if len(parts) != 2 or parts[0] not in _AUTHENTICATED_PROFILES:
        return None
    if _SHA256.fullmatch(parts[1]) is None:
        return None
    return parts[0], parts[1]


def interval_profile_matches(actual: object, policy: object) -> bool:
    """Preserve legacy exact IDs and accept only well-formed authenticated rows."""
    if not isinstance(actual, str) or not isinstance(policy, str):
        return False
    common = authenticated_common_profile(policy)
    if common is None:
        return actual == policy
    policy_parts = list(common)
    parts = actual.split(":")
    return (
        len(parts) == 3
        and parts[:2] == policy_parts
        and _SHA256.fullmatch(parts[2]) is not None
    )
