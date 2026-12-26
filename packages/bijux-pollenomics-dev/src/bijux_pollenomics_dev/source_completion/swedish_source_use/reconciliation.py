"""Reconcile actual publisher-authorized counts with the unresolved register."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from bijux_pollenomics.evidence.source_use.materialization import InternalResult
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)

from .neotoma_public import _POLICY_SHA256, _POLICY_URL
from .register import UseMatrix


def reconcile_public_counts(
    matrix: UseMatrix, results: Mapping[int, InternalResult]
) -> UseMatrix:
    """Credit only exact per-dataset internal count authorities already evaluated.

    This does not grant derived outputs, composite operations, coordinates,
    original acquisition custody or scientific approval. DOI-specific notices
    and public attribution remain a separate source review.
    """
    snapshot = matrix.summary.get("source_snapshot_id")
    if not isinstance(snapshot, str) or not snapshot.startswith("sha256:"):
        raise ValueError("Source-use matrix lacks its snapshot identity")
    known = {row["source_key"] for row in matrix.rows}
    approved: dict[str, dict[str, PublishedLicenseGrant]] = {}
    for dataset_id, result in results.items():
        if (
            type(dataset_id) is not int
            or dataset_id <= 0
            or not isinstance(result, InternalResult)
        ):
            raise ValueError("Public source result identity is invalid")
        key = f"neotoma:dataset:{dataset_id}"
        if key not in known or len(result.plan.sources) != 1:
            raise ValueError("Public source result is outside the register")
        source = result.plan.sources[0]
        if (
            source.native_key != key
            or source.source_revision_sha256 != snapshot.removeprefix("sha256:")
        ):
            raise ValueError(
                "Public source result differs from the registered snapshot"
            )
        if (
            result.plan.data_classes != ("counts",)
            or result.plan.purpose != "swedish-observation-review"
        ):
            raise ValueError("Public source result scope differs")
        grants: dict[str, PublishedLicenseGrant] = {}
        for authority in result.authorities:
            if (
                not isinstance(authority, PublishedLicenseGrant)
                or authority.issuer != "Neotoma Paleoecology Database"
                or authority.policy_url != _POLICY_URL
                or authority.policy_sha256 != _POLICY_SHA256
                or authority.request.source != source
                or authority.request.data_class != "counts"
                or authority.request.use not in {"analysis", "internal"}
                or authority.request.purpose != result.plan.purpose
                or authority.conditions
                != (("attribution", "required"), ("license", "CC-BY-4.0"))
                or authority.request.use in grants
            ):
                raise ValueError("Public source authority is incomplete or foreign")
            grants[authority.request.use] = authority
        if (
            set(grants) != {"analysis", "internal"}
            or len({g.evidence_sha256 for g in grants.values()}) != 1
        ):
            raise ValueError(
                "Both analysis and internal source uses must be authorized"
            )
        approved[key] = grants
    output: list[dict[str, Any]] = []
    for row in matrix.rows:
        copied = dict(row)
        dataset_grants = approved.get(row["source_key"])
        if (
            dataset_grants is not None
            and row["data_class"] == "counts"
            and row["use"] in dataset_grants
        ):
            grant = dataset_grants[row["use"]]
            copied.update(
                permission_status="verified_published_license",
                authorization="granted_for_declared_use",
                evidence_revision=grant.request.source.evidence_sha256,
                decision_id=grant.grant_id,
            )
        output.append(copied)
    if {row["source_key"] for row in output} != known:
        raise ValueError("Register source identities were lost")
    return UseMatrix(
        tuple(output),
        {
            **matrix.summary,
            "public_count_sources": len(approved),
            "granted_use_decisions": len(approved) * 2,
            "license_scope": "Current public Neotoma count observations for declared internal uses only; DOI notice assessment is separate.",
        },
        matrix.register_sha256,
    )
