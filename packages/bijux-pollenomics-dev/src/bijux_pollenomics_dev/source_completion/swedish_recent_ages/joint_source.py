"""Require matching age and observation authority before private computation."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, TypedDict, TypeVar

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)

from ..swedish_source_use.neotoma_chronology import materialize_public_chronology
from ..swedish_source_use.neotoma_public import materialize_public_observations

_PURPOSE = "swedish-recent-age-cereal-review"
_Result = TypeVar("_Result")


@dataclass(frozen=True)
class JointSourceResult:
    """Private result and the authorities that governed both source classes."""

    value: Any
    chronology_authorities: tuple[DecisionRecord | PublishedLicenseGrant, ...]
    observation_authorities: tuple[DecisionRecord | PublishedLicenseGrant, ...]


class _SourceArguments(TypedDict):
    policy_bytes: bytes
    capture_receipt_bytes: bytes
    trusted_capture_sha256: str
    public_responses: Mapping[int, bytes]
    reviewer_records: Sequence[DecisionRecord]
    reviewer_context: Mapping[str, str] | None
    verify_reviewer: DecisionVerifier | None
    purpose: str


def compute_with_joint_source(
    evidence: NeotomaEvidence,
    dataset_id: int,
    sample_ids: tuple[int, ...],
    *,
    policy_bytes: bytes,
    capture_receipt_bytes: bytes,
    trusted_capture_sha256: str,
    public_responses: Mapping[int, bytes],
    compute: Callable[[dict[str, Any], dict[int, Any]], _Result],
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> JointSourceResult:
    """Run a private computation only after both matched source uses succeed.

    The source-use results are materialized within this call and are never
    accepted from a caller-provided receipt. This does not grant publication,
    authenticate acquisition, or select a scientific chronology.
    """
    common: _SourceArguments = {
        "policy_bytes": policy_bytes,
        "capture_receipt_bytes": capture_receipt_bytes,
        "trusted_capture_sha256": trusted_capture_sha256,
        "public_responses": public_responses,
        "reviewer_records": reviewer_records,
        "reviewer_context": reviewer_context,
        "verify_reviewer": verify_reviewer,
        "purpose": _PURPOSE,
    }
    ages, age_refusals = materialize_public_chronology(
        evidence, {dataset_id: sample_ids}, **common
    )
    if age_refusals or set(ages) != {dataset_id}:
        raise SourceUseRefusal("Chronology source use was refused")
    observations, count_refusals = materialize_public_observations(
        evidence, (dataset_id,), **common
    )
    if count_refusals or set(observations) != {dataset_id}:
        raise SourceUseRefusal("Observation source use was refused")
    age_result, count_result = ages[dataset_id], observations[dataset_id]
    if (
        age_result.plan.purpose != _PURPOSE
        or count_result.plan.purpose != _PURPOSE
        or age_result.plan.sources != count_result.plan.sources
    ):
        raise SourceUseRefusal(
            "Chronology and observations have different source authority"
        )
    age_fields, all_counts = age_result.value, count_result.value
    if (
        not isinstance(age_fields, dict)
        or not isinstance(all_counts, dict)
        or set(age_fields.get("sample_ages", {}))
        != {str(sample) for sample in sample_ids}
        or any(sample not in all_counts for sample in sample_ids)
    ):
        raise SourceUseRefusal("Selected chronology and observation rosters differ")
    selected_counts = {sample: all_counts[sample] for sample in sample_ids}
    evidence.assert_unchanged()
    result = compute(age_fields, selected_counts)
    evidence.assert_unchanged()
    return JointSourceResult(result, age_result.authorities, count_result.authorities)
