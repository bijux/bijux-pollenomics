"""Controlled source-reuse and exposure examples without empirical admission."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class PollenRow:
    """One edition-local row with an independently declared source identity."""

    local_key: str
    source_identity: str | None
    identity_verified: bool


def pollen_correspondence(
    predecessor: tuple[PollenRow, ...],
    successor: tuple[PollenRow, ...],
    *,
    predecessor_complete: bool,
    successor_complete: bool,
) -> dict[str, list[str]]:
    """Classify declared identity only; names or edition succession do not match rows.

    Completeness and identity verification are caller declarations, not provider
    authentication. Unresolved rows cannot be called shared or absent.
    """
    if type(predecessor_complete) is not bool or type(successor_complete) is not bool:
        raise ValueError("Edition completeness must be explicit")

    def inspect(rows: tuple[PollenRow, ...]) -> dict[str, PollenRow]:
        keys: set[str] = set()
        identities: dict[str, PollenRow] = {}
        for row in rows:
            if (
                not isinstance(row, PollenRow)
                or not isinstance(row.local_key, str)
                or not row.local_key.strip()
                or row.local_key in keys
                or type(row.identity_verified) is not bool
                or (
                    row.source_identity is not None
                    and (
                        not isinstance(row.source_identity, str)
                        or not row.source_identity.strip()
                    )
                )
                or (row.identity_verified and row.source_identity is None)
            ):
                raise ValueError("Invalid or repeated declared pollen row")
            keys.add(row.local_key)
            if row.identity_verified:
                assert row.source_identity is not None
                if row.source_identity in identities:
                    raise ValueError("Repeated verified source identity within edition")
                identities[row.source_identity] = row
        return identities

    old, new = inspect(predecessor), inspect(successor)
    shared = sorted(old.keys() & new.keys())
    old_identity_complete = predecessor_complete and all(
        row.identity_verified for row in predecessor
    )
    new_identity_complete = successor_complete and all(
        row.identity_verified for row in successor
    )
    return {
        "shared_verified_identities": shared,
        "successor_only": sorted(new[k].local_key for k in new.keys() - old.keys())
        if old_identity_complete
        else [],
        "predecessor_only": sorted(old[k].local_key for k in old.keys() - new.keys())
        if new_identity_complete
        else [],
        "unresolved_predecessor": sorted(
            row.local_key
            for row in predecessor
            if not row.identity_verified
            or (not new_identity_complete and row.source_identity not in new)
        ),
        "unresolved_successor": sorted(
            row.local_key
            for row in successor
            if not row.identity_verified
            or (not old_identity_complete and row.source_identity not in old)
        ),
    }


def exposure_design(
    cases: tuple[str, ...],
    exposed: tuple[str, ...],
    *,
    threshold_predeclared: bool,
    threshold_changed_after_view: bool,
) -> dict[str, object]:
    """Keep observed case exposure separate from a prospective threshold."""
    if (
        type(threshold_changed_after_view) is not bool
        or type(threshold_predeclared) is not bool
    ):
        raise ValueError("Threshold timing must be explicit")
    if (
        any(not isinstance(key, str) or not key.strip() for key in cases + exposed)
        or len(set(cases)) != len(cases)
        or len(set(exposed)) != len(exposed)
        or not set(exposed) <= set(cases)
    ):
        raise ValueError("Exposure identities must be distinct members of the frame")
    return {
        "untouched_case_ids": sorted(set(cases) - set(exposed)),
        "design_status": "exploratory"
        if threshold_changed_after_view
        else "declared_before_results"
        if threshold_predeclared
        else "unresolved_without_prospective_declaration",
        "scope": "caller-supplied exposure record; not independent review or source authentication",
    }


def common_driver_control() -> dict[str, object]:
    """Show a synthetic shared driver without making inferential claims."""
    driver = (Fraction(0), Fraction(1), Fraction(2), Fraction(3))
    left = tuple(1 + 2 * value for value in driver)
    right = tuple(5 + 3 * value for value in driver)
    mean_left, mean_right = sum(left) / len(left), sum(right) / len(right)
    covariance = sum(
        (a - mean_left) * (b - mean_right) for a, b in zip(left, right, strict=True)
    ) / len(left)
    residual_left = tuple(a - (1 + 2 * z) for a, z in zip(left, driver, strict=True))
    residual_right = tuple(b - (5 + 3 * z) for b, z in zip(right, driver, strict=True))
    return {
        "scope": "synthetic shared driver only; no modeled or observed Swedish source values",
        "raw_covariance": str(covariance),
        "left_residuals": [str(x) for x in residual_left],
        "right_residuals": [str(x) for x in residual_right],
        "spatial_blocks": 2,
        "inferential_claim": "withheld_too_few_independent_blocks",
        "residual_association": "undefined_when_both_residual_vectors_are_constant",
        "causality": "not_established",
    }
