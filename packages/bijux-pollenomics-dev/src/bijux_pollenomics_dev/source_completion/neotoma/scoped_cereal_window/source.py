"""Acquire the named private grants and reconcile original native sample owners."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    NeotomaEvidence,
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)

from ...swedish_recent_ages.joint_source import compute_with_joint_source
from .requests import Owner, Request

CAPTURE_SHA256 = "cb2bddcd67183acd9837734428b4633d982429fb1629d1e5781026f58e6bf493"
RAW = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads")
RELATIONAL = Path("data/neotoma/relational")
_CAL_BP = "Calibrated radiocarbon years BP"


@dataclass(frozen=True)
class Point:
    """An exact source point or an explicit withheld source date."""

    status: str
    tenths_bp: int | None


@dataclass(frozen=True)
class Sample:
    """A native analysis unit with its dated source rows in private custody."""

    analysis_unit: int
    point: Point
    observations: list[dict[str, Any]]


@dataclass(frozen=True)
class Profile:
    """One independently corroborated profile with freshly acquired joint authority."""

    snapshot: str
    response: str
    samples: dict[int, Sample]
    authority: dict[str, Any]


@dataclass(frozen=True)
class WithheldProfile:
    """A registered census whose required joint source use was refused."""

    registered_samples: int
    reason: str


def point_age(claims: object, owner: Owner) -> Point:
    """Preserve exact calibrated points and reject unsupported age representations."""
    if not isinstance(claims, list) or any(
        not isinstance(claim, dict) for claim in claims
    ):
        return Point("unavailable_chronology", None)
    selected = [
        claim
        for claim in claims
        if type(claim.get("chronologyid")) is int
        and claim["chronologyid"] == owner.chronology
    ]
    if len(selected) != 1:
        return Point(
            "unavailable_chronology" if not selected else "ambiguous_chronology", None
        )
    (claim,) = selected
    if (
        claim.get("agetype") != _CAL_BP
        or claim.get("chronologyname") != owner.chronology_name
    ):
        return Point("unsupported_source_date", None)
    if claim.get("ageolder") is not None or claim.get("ageyounger") is not None:
        return Point("unsupported_age_interval", None)
    value = claim.get("age")
    if type(value) not in (int, Decimal):
        return Point("unsupported_point_precision", None)
    # Work with the original base-ten numerator and denominator, independent of the
    # active Decimal context. A positive result must represent exactly one tenth BP.
    decimal = Decimal(value)
    exponent = decimal.as_tuple().exponent
    if not isinstance(exponent, int) or decimal.adjusted() > 8 or exponent < -64:
        return Point("unsupported_point_precision", None)
    numerator, denominator = decimal.as_integer_ratio()
    tenths, remainder = divmod(numerator * 10, denominator)
    if remainder:
        return Point("unsupported_point_precision", None)
    if tenths < 0:
        return Point("negative_point_withheld", tenths)
    return Point("eligible_point", tenths)


def _native_id(value: object, prefix: str) -> int:
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValueError("Cereal witness normalized owner identity is unavailable")
    suffix = value.removeprefix(prefix)
    number = int(suffix)
    if number <= 0 or str(number) != suffix:
        raise ValueError("Cereal witness normalized owner identity is malformed")
    return number


def _census(
    evidence: NeotomaEvidence, owners: dict[int, Owner]
) -> dict[int, dict[int, int]]:
    rosters: dict[int, dict[int, int]] = {dataset: {} for dataset in owners}
    by_id = {f"neotoma:dataset:{dataset}": owner for dataset, owner in owners.items()}
    for record in evidence.rows("samples"):
        row = record.payload()
        dataset_key = row.get("dataset_id")
        owner = by_id.get(dataset_key) if isinstance(dataset_key, str) else None
        if owner is None:
            continue
        if (
            _native_id(row["site_id"], "neotoma:site:") != owner.site
            or _native_id(row["collection_unit_id"], "neotoma:collection-unit:")
            != owner.collection
        ):
            raise ValueError(
                "Registered cereal witness profile has a foreign native owner"
            )
        sample = _native_id(row["sample_id"], "neotoma:sample:")
        unit = row["source_analysis_unit_id"]
        if type(unit) is not int or unit <= 0 or row["source_sample_id"] != sample:
            raise ValueError(
                "Registered cereal witness native sample or analysis unit is invalid"
            )
        if sample in rosters[owner.dataset]:
            raise ValueError("Registered cereal witness sample is duplicated")
        rosters[owner.dataset][sample] = unit
    samples_seen: set[int] = set()
    units_seen: set[int] = set()
    for roster in rosters.values():
        if (
            not roster
            or samples_seen & roster.keys()
            or len(set(roster.values())) != len(roster)
            or units_seen.intersection(roster.values())
        ):
            raise ValueError(
                "Registered cereal witness samples or analysis units do not partition the profiles"
            )
        samples_seen.update(roster)
        units_seen.update(roster.values())
    return rosters


def _join(
    owner: Owner,
    roster: dict[int, int],
    fields: dict[str, Any],
    counts: dict[int, Any],
) -> dict[int, Sample]:
    if (
        (fields["site_id"], fields["collection_unit_id"], fields["dataset_id"])
        != (owner.site, owner.collection, owner.dataset)
        or counts.keys() != roster.keys()
        or set(fields["sample_ages"]) != {str(sample) for sample in roster}
        or set(fields["sample_support"]) != {str(sample) for sample in roster}
    ):
        raise ValueError(
            "Authorized cereal witness profile changes the independent native sample roster"
        )
    samples = {}
    for sample, unit in sorted(roster.items()):
        support = fields["sample_support"][str(sample)]["analysisunitid"]
        if (
            not support["present"]
            or type(support["value"]) is not int
            or support["value"] != unit
        ):
            raise ValueError(
                "Authorized cereal witness analysis unit differs from its independent owner"
            )
        age = fields["sample_ages"][str(sample)]
        samples[sample] = Sample(
            unit,
            point_age(age["value"] if age["present"] else None, owner),
            counts[sample],
        )
    return samples


def acquire(
    repository: Path, authority: Path, requests: tuple[Request, ...]
) -> dict[int, Profile | WithheldProfile]:
    """Read the exact native census and obtain matching count and chronology grants."""
    owners = {request.owner.dataset: request.owner for request in requests}
    evidence = read_neotoma_evidence(repository / RAW, repository / RELATIONAL)
    rosters = _census(evidence, owners)
    policy = read_regular_file(authority / "neotoma-policy.html", max_bytes=512 * 1024)
    capture = read_regular_file(
        authority / "current-public-dataset-comparison.json", max_bytes=512 * 1024
    )
    result: dict[int, Profile | WithheldProfile] = {}
    for dataset, owner in owners.items():
        roster = rosters[dataset]
        response = read_regular_file(
            authority / "public-downloads" / f"{dataset}.json",
            max_bytes=8 * 1024 * 1024,
        )
        try:
            joint = compute_with_joint_source(
                evidence,
                dataset,
                tuple(sorted(roster)),
                policy_bytes=policy,
                capture_receipt_bytes=capture,
                trusted_capture_sha256=CAPTURE_SHA256,
                public_responses={dataset: response},
                compute=lambda fields, counts: _join(owner, roster, fields, counts),
            )
        except SourceUseRefusal:
            result[dataset] = WithheldProfile(len(roster), "joint_source_use_refused")
            continue
        grants = (*joint.chronology_authorities, *joint.observation_authorities)
        verified = [
            grant for grant in grants if isinstance(grant, PublishedLicenseGrant)
        ]
        if len(verified) != len(grants):
            raise ValueError(
                "The cereal witness requires evidence from its public publisher grants"
            )
        sources = {grant.request.source for grant in verified}
        policies = {
            (grant.issuer, grant.policy_url, grant.conditions) for grant in verified
        }
        purposes = {grant.request.purpose for grant in verified}
        if (
            len(policies) != 1
            or len(sources) != 1
            or len(purposes) != 1
            or next(iter(sources)).native_key != f"neotoma:dataset:{dataset}"
            or next(iter(sources)).evidence_sha256 != sha256(response).hexdigest()
        ):
            raise ValueError(
                "Cereal witness authority is inconsistent across source classes"
            )
        source = next(iter(sources))
        issuer, policy_url, conditions = next(iter(policies))
        result[dataset] = Profile(
            source.source_revision_sha256,
            source.evidence_sha256,
            joint.value,
            {
                "purpose": next(iter(purposes)),
                "licensor": issuer,
                "policy_url": policy_url,
                "conditions": dict(conditions),
                "policy_sha256": sha256(policy).hexdigest(),
                "capture_sha256": CAPTURE_SHA256,
                "source_snapshot_sha256": source.source_revision_sha256,
                "response_sha256": source.evidence_sha256,
                "grants": sorted(grant.grant_id for grant in verified),
            },
        )
    evidence.assert_unchanged()
    return result
