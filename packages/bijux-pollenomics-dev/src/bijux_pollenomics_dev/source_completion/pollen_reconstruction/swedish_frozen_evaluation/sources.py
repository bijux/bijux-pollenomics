"""Qualify exact public source records for private Swedish score analysis."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import SourceIdentity, UseRequest
from bijux_pollenomics.evidence.source_use.materialization import (
    MaterializationPlan,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)

from ...swedish_direct_pollen import DATASETS, _records
from ...swedish_owner_roster import SCHEMA as OWNER_ROSTER_SCHEMA
from ...swedish_source_use.neotoma_chronology import _fields
from ...swedish_source_use.neotoma_json import decode_neotoma_source
from ...swedish_source_use.neotoma_public import (
    _POLICY_SHA256,
    _POLICY_URL,
    _dataset_response_with_site,
    _native_owner,
    _same_native_value,
    _samples,
)
from ..swedish_score_review import _json_unique

_POINT_STUDY = Path(
    "docs/report/pollen-reconstruction/swedish-direct-pollen/config.json"
)
_POINT_STUDY_SHA256 = "9e330aec087180acb11638f544e773f53b6ffc1444da4e4d9840e53ad1849fd0"
RAW_ROOT = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads")
_RAW_SHA256 = {
    "part-004.json": "d96046c88b497ba07082120e446fecacad0d9b5533d8960bdbc03811976ea435",
    "part-008.json": "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134",
}
_SOURCE_SNAPSHOT = "b2bcb99157e10b0c9f13c228acc12eabcb39d96a1f39c86ec25e34aacd78c791"
_CAPTURE_SHA256 = "cb2bddcd67183acd9837734428b4633d982429fb1629d1e5781026f58e6bf493"
_PURPOSE = "swedish-frozen-direct-pollen-evaluation"
_ADDITIONAL = "54020"
_DOI_PREFIX = "10.21233/"
_DOI_SHA256 = {
    "0msh-1a51": "4e2ebd97506df6dc348eb20f2efe0c41b192c98979620d5a2f733a2f2a00b9a3",
    "2vzb-bg61": "2334dae9f47d243c64d9bdceef37f8161d18874e028514ccf41d5d46f83640ef",
    "6d46-a609": "e18390f2f8db93356f9bc85429a578c04cb9d5470f5be7b9f83fe07d52db3088",
    "a5hn-ww50": "17ac39ab054e57332efba88263447952d9bdce47c5ccca8a7d6a6ef7982629fc",
    "mhqn-eq25": "60d2cff07a7e6c77b5d0395ff3b50a0c8f009ce6e6e0ec62f06884d2d2a493cb",
    "pqft-gy26": "f2db3de52dc9103372e72c9628c1744b308143f4a39587f39748ea45202f3314",
    "tgwg-z760": "7adfcb41ca6273b17bda7e3dcb40cfdc0aa5b7c5e1c766743c23f6e2fcbe74c2",
}
_SCOPE = ("counts", "chronology", "coordinates")
_EXTRA_USES = (("coordinates", "coordinate"), ("exports", "internal"))
_NOTICE = "https://localcontexts.org/notice/open-to-collaborate/"


@dataclass(frozen=True)
class AuthorityInputs:
    """Retained licensor evidence and reviewed public response inputs."""

    policy: Path
    capture: Path
    responses: Path
    doi_records: Path


@dataclass(frozen=True)
class QualifiedStudy:
    """An exact held-out study design and its private use receipt."""

    config: dict[str, Any]
    authority: dict[str, Any]


def _pinned(path: Path, expected: str) -> bytes:
    raw = read_regular_file(path, max_bytes=8 * 1024**2)
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Swedish score authority differs: {path.name}")
    return raw


def _doi_record(raw: bytes, expected_id: str) -> dict[str, Any]:
    record = decode_neotoma_source(raw)["data"]["attributes"]
    rights = record.get("rightsList")
    if (
        record.get("doi") != expected_id
        or record.get("state") != "findable"
        or not isinstance(rights, list)
        or not any(r.get("rights") == "CC-BY4" for r in rights)
        or any(
            r.get("rights") != "CC-BY4" and r.get("rightsUri") != _NOTICE
            for r in rights
        )
    ):
        raise ValueError(
            "Swedish score DOI licensing or notice differs from the reviewed scope"
        )
    return {
        "doi": expected_id,
        "record_sha256": sha256(raw).hexdigest(),
        "creators": [creator["name"] for creator in record["creators"]],
        "local_contexts_open_to_collaborate": any(
            r.get("rightsUri") == _NOTICE for r in rights
        ),
    }


def _matched(
    identity: int, native: dict[str, Any], public: bytes
) -> tuple[dict[str, Any], dict[str, Any], list[int]]:
    public_site, public_dataset = _dataset_response_with_site(public, identity)
    native_site = native["site"]
    native_dataset = native_site["collectionunit"]["dataset"]
    samples = sorted(_samples(public_dataset))
    public_point = decode_neotoma_source(public_site["geography"])
    if (
        _native_owner(native_site) != _native_owner(public_site)
        or public_dataset.get("database") != "European Pollen Database"
        or public_dataset.get("datasettype") != "pollen"
        or not _same_native_value(_samples(native_dataset), _samples(public_dataset))
        or not _same_native_value(
            _fields(native_site, identity, tuple(samples)),
            _fields(public_site, identity, tuple(samples)),
        )
        or not _same_native_value(
            decode_neotoma_source(native_site["geography"]), public_point
        )
        or public_point.get("type") != "Point"
        or set(public_point) != {"type", "crs", "coordinates"}
        or public_point["crs"] != {"type": "name", "properties": {"name": "EPSG:4326"}}
        or not isinstance(point := public_point["coordinates"], list)
        or len(point) != 2
        or any(type(value) not in (int, Decimal) for value in point)
        or not -180 <= point[0] <= 180
        or not -90 <= point[1] <= 90
    ):
        raise ValueError(
            "Public Swedish score owner, full census or point geometry differs"
        )
    return public_site, public_dataset, samples


def read_study(
    repository: Path, inputs: AuthorityInputs, *, original_roster: bool = False
) -> QualifiedStudy:
    """Authorize exact public counts, all sample ages and source points internally."""
    _pinned(inputs.policy, _POLICY_SHA256)
    capture = decode_neotoma_source(_pinned(inputs.capture, _CAPTURE_SHA256))
    if capture.get("policy_sha256") != _POLICY_SHA256:
        raise ValueError("Swedish public download capture uses a different policy")
    entries = {row["dataset_id"]: row for row in capture["results"]}
    if len(entries) != len(capture["results"]):
        raise ValueError("Swedish public download capture contains duplicate IDs")
    specs = DATASETS.copy()
    if not original_roster:
        specs[_ADDITIONAL] = {
            "site_id": "28887",
            "collection_unit_id": "39256",
            "dataset_type": "pollen",
            "database": "European Pollen Database",
            "part": "part-008.json",
        }
    records, source_hashes = _records(
        repository / RAW_ROOT, specs, decode=decode_neotoma_source
    )
    if source_hashes != _RAW_SHA256:
        raise ValueError("Swedish score native source edition differs")
    config: dict[str, Any] = _json_unique(
        _pinned(repository / _POINT_STUDY, _POINT_STUDY_SHA256)
    )
    if not original_roster:
        config["owner_roster_schema"] = OWNER_ROSTER_SCHEMA
        config["fixed_clr_rbf"]["distance_scale"] = (
            "median positive pairwise training distance"
        )
        config["grouping"] = (
            "Whole physical-site holdout across the four exact named EPD dataset owners"
        )
    capture_members: dict[str, bytes] = {}
    source_ids: list[SourceIdentity] = []
    receipt_sources = {}
    for key, spec in specs.items():
        identity = int(key)
        entry = entries[identity]
        if (
            entry["url"] != f"https://api.neotomadb.org/v2.0/data/downloads/{identity}"
            or entry["http_status"] != 200
        ):
            raise ValueError(
                "Swedish public response is unavailable for the declared owner"
            )
        digest = entry["response_sha256"]
        raw = _pinned(inputs.responses / f"{identity}.json", digest)
        public_site, public_dataset, samples = _matched(identity, records[key], raw)
        doi_records = []
        for doi in sorted({value.casefold() for value in public_dataset["doi"]}):
            slug = doi.removeprefix(_DOI_PREFIX)
            if not doi.startswith(_DOI_PREFIX) or slug not in _DOI_SHA256:
                raise ValueError("Swedish score DOI is outside the reviewed corpus")
            doi_records.append(
                _doi_record(
                    _pinned(inputs.doi_records / f"{slug}.json", _DOI_SHA256[slug]), doi
                )
            )
        if not doi_records:
            raise ValueError("Swedish score dataset attribution is missing")
        native_key = f"neotoma:dataset:{identity}"
        source_ids.append(SourceIdentity(native_key, _SOURCE_SNAPSHOT, digest))
        capture_members[native_key] = raw
        receipt_sources[key] = {
            "site_id": spec["site_id"],
            "collection_unit_id": spec["collection_unit_id"],
            "matched_native_samples": len(samples),
            "native_file": spec["part"],
            "public_response_sha256": digest,
            "constituent_database": public_dataset["database"],
            "dataset_doi_evidence": doi_records,
            "original_investigators": [
                f"{p.get('firstname', '')} {p.get('familyname', '')}".strip()
                for p in public_dataset.get("datasetpi", [])
            ],
            "site_label": public_site["sitename"],
        }
    plan = MaterializationPlan(tuple(source_ids), _SCOPE, _PURPOSE)
    conditions = (
        ("attribution", "required"),
        ("license", "CC-BY-4.0"),
        ("output", "private"),
    )
    uses = (
        tuple(
            (kind, use)
            for kind in _SCOPE
            for use in ("analysis", "internal", "derivative")
        )
        + _EXTRA_USES
    )
    grants = tuple(
        PublishedLicenseGrant(
            f"{source.native_key}:{kind}:{use}:{_PURPOSE}",
            "Neotoma Paleoecology Database",
            _POLICY_URL,
            _POLICY_SHA256,
            _CAPTURE_SHA256,
            UseRequest(source, kind, use, _PURPOSE),
            conditions,
        )
        for source in source_ids
        for kind, use in uses
    )

    def design(public_responses: Mapping[str, bytes]) -> dict[str, Any]:
        for key, spec in specs.items():
            dataset_key = f"neotoma:dataset:{key}"
            site, _ = _dataset_response_with_site(
                public_responses[dataset_key], int(key)
            )
            lon, lat = decode_neotoma_source(site["geography"])["coordinates"]
            declaration = {
                "label": config["sites"].get(key, {}).get("label", site["sitename"]),
                "site_id": spec["site_id"],
                "record_id": f"neotoma-dataset:{key}",
                "group_id": f"neotoma-site:{spec['site_id']}",
                "latitude": float(lat),
                "longitude": float(lon),
            }
            if key != _ADDITIONAL and config["sites"][key] != declaration:
                raise ValueError(
                    "Swedish score point differs from the original study declaration"
                )
            config["sites"][key] = declaration | (
                {"source": spec} if key == _ADDITIONAL else {}
            )
        return config

    result = materialize_internal(
        plan,
        (),
        context=dict(conditions),
        verify=None,
        license_grants=grants,
        verify_license=lambda grant: grant in grants,
        additional_requirements=_EXTRA_USES,
        load_source=lambda source: capture_members[source.native_key],
        compute=design,
    )
    return QualifiedStudy(
        result.value,
        {
            "purpose": plan.purpose,
            "licensor": "Neotoma Paleoecology Database",
            "policy_url": _POLICY_URL,
            "policy_sha256": _POLICY_SHA256,
            "capture_receipt_sha256": _CAPTURE_SHA256,
            "source_snapshot_sha256": _SOURCE_SNAPSHOT,
            "raw_source_sha256": source_hashes,
            "approved_scope": "Private matched counts, complete source point-age support and released source points under CC-BY-4.0. No geographic release, original acquisition authentication, altered position or community consent claim.",
            "datasets": receipt_sources,
            "grant_ids": sorted(grant.grant_id for grant in grants),
        },
    )
