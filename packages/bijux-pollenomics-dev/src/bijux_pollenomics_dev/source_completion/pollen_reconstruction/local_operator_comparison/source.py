"""Authorize and reconcile the source-point and comparable local-case rosters."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.native_elements import (
    is_native_pollen,
)
from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    MaterializationPlan,
    SourceUseRefusal,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.endpoints import (
    source_window,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_chronology import (
    materialize_public_chronology,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_public import (
    materialize_public_observations,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    LOCAL_OPERATOR_COMPARISON,
)

DATASETS = (23013, 53999, 54001)
MODELS = {23013: 13366, 53999: 38421, 54001: 38422}
OWNERS = {23013: (3204, 16622), 53999: (28871, 39240), 54001: (28872, 39241)}
TAXON_IDS = {"Betula": 29, "Poaceae": 417}
SOURCE_SNAPSHOT = (
    "sha256:b2bcb99157e10b0c9f13c228acc12eabcb39d96a1f39c86ec25e34aacd78c791"
)
EXPECTED = {
    23013: (9, 434, 957),
    53999: (15, 673, 4625),
    54001: (5, 623, 84),
}


def _source_window(claim: Mapping[str, Any]) -> int | None:
    """Call the maintained owner only if decimal-to-binary conversion is stable."""
    normalized = dict(claim)
    for name in ("age", "ageyounger", "ageolder"):
        value = normalized.get(name)
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise ValueError("Non-finite source age")
            converted = float(value)
            if Decimal(str(converted)) != value:
                raise ValueError(
                    "Source age conversion is not decimal-round-trip-preserving"
                )
            normalized[name] = converted
    return source_window(normalized)


def summarize_rosters(
    counts: Mapping[int, Mapping[int, list[Any]]],
    chronology: Mapping[int, Mapping[str, Any]],
) -> dict[str, Any]:
    """Keep historical point membership distinct from current comparable ages."""
    if set(counts) != set(DATASETS) or set(chronology) != set(DATASETS):
        raise ValueError("The conditional source dataset roster differs")
    result: dict[str, Any] = {}
    for dataset in DATASETS:
        by_sample = counts[dataset]
        source = chronology[dataset]
        if (
            source.get("site_id"),
            source.get("collection_unit_id"),
            source.get("dataset_id"),
        ) != (*OWNERS[dataset], dataset):
            raise ValueError("Source site, unit or dataset owner differs")
        model_field = source.get("chronologies")
        if (
            not isinstance(model_field, dict)
            or model_field.get("present") is not True
            or not isinstance(model_field.get("value"), list)
        ):
            raise ValueError("Source model inventory is unavailable")
        wrappers = model_field["value"]
        models = [row.get("chronology") for row in wrappers if isinstance(row, dict)]
        matches = [
            row
            for row in models
            if isinstance(row, dict)
            and type(row.get("chronologyid")) is int
            and row["chronologyid"] == MODELS[dataset]
        ]
        if (
            len(matches) != 1
            or not isinstance(matches[0].get("chronology"), dict)
            or matches[0]["chronology"].get("modelagetype")
            != "Calibrated radiocarbon years BP"
        ):
            raise ValueError("Source model identity or age type is unavailable")
        ages = source["sample_ages"]
        if {str(key) for key in by_sample} != set(ages):
            raise ValueError("Count and chronology sample identities differ")
        groups: dict[str, list[int]] = {"point_only": [], "comparable": []}
        sums: dict[str, Counter[str]] = {
            "point_only": Counter(),
            "comparable": Counter(),
        }
        excluded: list[dict[str, Any]] = []
        for identity, datum in by_sample.items():
            wrapped = ages[str(identity)]
            if wrapped["present"] is not True or wrapped["value"] is None:
                continue
            if not isinstance(wrapped["value"], list):
                raise ValueError("Source age field is malformed")
            matching = []
            for claim in wrapped["value"]:
                if not isinstance(claim, dict):
                    raise ValueError("Source age occurrence is malformed")
                if (
                    type(claim.get("chronologyid")) is not int
                    or claim["chronologyid"] != MODELS[dataset]
                ):
                    continue
                if claim.get("agetype") != "Calibrated radiocarbon years BP":
                    raise ValueError("Source claim and model age types differ")
                value = claim.get("age")
                if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
                    continue
                point = Decimal(value)
                if not point.is_finite():
                    raise ValueError("Non-finite source age")
                if Decimal(100) <= point < Decimal(350):
                    matching.append(claim)
            if not matching:
                continue
            if len(matching) != 1:
                raise ValueError("Sample has repeated source-model points")
            claim = matching[0]
            comparable = _source_window(claim) == 1
            if not comparable:
                normalized = {
                    k: float(v) if isinstance(v, Decimal) else v
                    for k, v in claim.items()
                }
                excluded.append(
                    {
                        "sample_id": identity,
                        "reason": age_temporal_posture(normalized)["reason_code"],
                    }
                )
            for group in groups:
                if group == "comparable" and not comparable:
                    continue
                groups[group].append(identity)
                for observation in datum:
                    if not isinstance(observation, dict):
                        raise ValueError("Source observation is malformed")
                    label = observation.get("variablename")
                    if label not in {"Betula", "Poaceae"}:
                        continue
                    value = observation.get("value")
                    if (
                        not is_native_pollen(
                            observation.get("element"), observation.get("elementtype")
                        )
                        or type(observation.get("taxonid")) is not int
                        or observation["taxonid"] != TAXON_IDS[label]
                        or observation.get("units") != "NISP"
                        or isinstance(value, bool)
                        or not isinstance(value, (int, Decimal))
                        or not Decimal(value).is_finite()
                        or value < 0
                        or Decimal(value) != Decimal(value).to_integral_value()
                    ):
                        raise ValueError(
                            "Source panel observation has unsupported units or value"
                        )
                    sums[group][label] += int(value)
        result[str(dataset)] = {
            group: {
                "sample_ids": sorted(groups[group]),
                "sample_count": len(groups[group]),
                "counts": {
                    label: str(sums[group][label]) for label in ("Betula", "Poaceae")
                },
            }
            for group in groups
        }
        result[str(dataset)]["point_only_exclusions_from_comparable"] = excluded
    return result


def capture_case(
    evidence: NeotomaEvidence,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> InternalResult:
    """Authorize all source classes and bind the joint roster to public bytes.

    The caller must supply evidence returned by the canonical validated source
    reader; a constructed value is not an authentication of source custody.
    Source correspondence reads custody inputs before the analytical callback.
    The result is private, attribution is required, and no scientific age or
    vegetation-cover admission follows from the use grant.
    """
    if evidence.manifest().get("source_snapshot_id") != SOURCE_SNAPSHOT:
        raise ValueError("The frozen conditional source snapshot differs")
    paths = (
        policy,
        capture_receipt,
        *(public_responses / f"{identity}.json" for identity in DATASETS),
    )
    files = {
        path: read_regular_file(path, max_bytes=128 * 1024 * 1024) for path in paths
    }
    bodies = {
        identity: files[public_responses / f"{identity}.json"] for identity in DATASETS
    }
    args: dict[str, Any] = {
        "policy_bytes": files[policy],
        "capture_receipt_bytes": files[capture_receipt],
        "trusted_capture_sha256": trusted_capture_sha256,
        "public_responses": bodies,
        "reviewer_records": reviewer_records,
        "reviewer_context": reviewer_context,
        "verify_reviewer": verify_reviewer,
        "purpose": LOCAL_OPERATOR_COMPARISON,
    }
    counts, count_refusals = materialize_public_observations(evidence, DATASETS, **args)
    if count_refusals or set(counts) != set(DATASETS):
        raise SourceUseRefusal("Local comparison source counts were refused")
    count_values = {identity: counts[identity].value for identity in DATASETS}
    targets = {identity: tuple(sorted(count_values[identity])) for identity in DATASETS}
    ages, age_refusals = materialize_public_chronology(evidence, targets, **args)
    if age_refusals or set(ages) != set(DATASETS):
        raise SourceUseRefusal("Local comparison source chronology was refused")
    sources = tuple(counts[identity].plan.sources[0] for identity in DATASETS)
    if any(
        counts[identity].plan.sources != ages[identity].plan.sources
        for identity in DATASETS
    ):
        raise ValueError(
            "Count and chronology authorities identify different source bytes"
        )
    grants: dict[str, PublishedLicenseGrant] = {}
    for identity in DATASETS:
        for result in (counts[identity], ages[identity]):
            for authority in result.authorities:
                if isinstance(authority, PublishedLicenseGrant):
                    existing = grants.get(authority.grant_id)
                    if existing is not None and existing != authority:
                        raise ValueError("Conflicting source licence identities")
                    grants[authority.grant_id] = authority
    plan = MaterializationPlan(
        sources, ("counts", "chronology", "metadata"), LOCAL_OPERATOR_COMPARISON
    )
    allowed = tuple(grants.values())
    value = materialize_internal(
        plan,
        reviewer_records,
        context={
            **dict(reviewer_context or {}),
            "license": "CC-BY-4.0",
            "attribution": "required",
        },
        verify=verify_reviewer,
        license_grants=allowed,
        verify_license=lambda grant: grant in allowed,
        additional_requirements=(("exports", "internal"),),
        load_source=lambda source: bodies[int(source.native_key.rsplit(":", 1)[1])],
        compute=lambda _captured: summarize_rosters(
            count_values, {identity: ages[identity].value for identity in DATASETS}
        ),
    )
    for identity, expected in EXPECTED.items():
        row = value.value[str(identity)]["point_only"]
        actual = (
            row["sample_count"],
            int(row["counts"]["Betula"]),
            int(row["counts"]["Poaceae"]),
        )
        if actual != expected:
            raise ValueError(
                "The historical point-only panel differs from the frozen case"
            )
    if any(
        read_regular_file(path, max_bytes=128 * 1024 * 1024) != raw
        for path, raw in files.items()
    ):
        raise ValueError("Source-use authority inputs changed during comparison")
    evidence.assert_unchanged()
    return value
