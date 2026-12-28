"""Guard internal use of current public Neotoma observations against retained sources."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from hashlib import sha256
import math
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.collection.sources.neotoma.source_ownership.native_dataset import (
    native_dataset,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
    SourceIdentity,
    UseRequest,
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

from .neotoma_json import decode_neotoma_source
from .purposes import (
    CEREAL_CROSSWALK_DATASETS,
    CEREAL_SOURCE_CROSSWALK,
    PRIVATE_COUNT_PURPOSES,
)

_POLICY_URL = "https://www.neotomadb.org/data/data-use-and-embargo-policy"
_POLICY_SHA256 = "ba75c8f22491f5b5e83a835f964aedea53b62e526cf6ea36bb10b376e774b3a4"
_PURPOSE = "swedish-observation-review"


class PublicDatasetIdentityError(ValueError):
    """A well-formed current response names a different native dataset."""


def _dataset_response_with_site(
    raw: bytes, identity: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    body = decode_neotoma_source(raw)
    if not isinstance(body, dict):
        raise ValueError("Public response is not an object")
    data = body.get("data")
    if body.get("status") != "success" or not isinstance(data, list) or len(data) != 1:
        raise ValueError("Public response does not contain exactly one dataset")
    item = data[0]
    if not isinstance(item, dict) or not isinstance(item.get("site"), dict):
        raise ValueError("Public response lacks a site")
    dataset = native_dataset(item["site"])
    if not isinstance(dataset, dict) or type(dataset.get("datasetid")) is not int:
        raise ValueError("Public response dataset identity is invalid")
    if dataset["datasetid"] != identity:
        raise PublicDatasetIdentityError("Public response dataset identity differs")
    return item["site"], dataset


def _dataset_response(raw: bytes, identity: int) -> dict[str, Any]:
    return _dataset_response_with_site(raw, identity)[1]


def _native_owner(site: dict[str, Any]) -> tuple[int, int]:
    unit = site.get("collectionunit")
    if not isinstance(unit, dict):
        raise ValueError("Public or retained source lacks a native collection owner")
    return positive_native_id(site.get("siteid")), positive_native_id(
        unit.get("collectionunitid")
    )


def _samples(dataset: Mapping[str, Any]) -> dict[int, list[Any]]:
    rows = dataset.get("samples")
    if not isinstance(rows, list):
        raise ValueError("Source dataset lacks samples")
    result: dict[int, list[Any]] = {}
    for sample in rows:
        if not isinstance(sample, dict):
            raise ValueError("Source sample is invalid")
        identity, datum = sample.get("sampleid"), sample.get("datum")
        if (
            type(identity) is not int
            or identity <= 0
            or identity in result
            or not isinstance(datum, list)
        ):
            raise ValueError("Source sample identity or observations are invalid")
        result[identity] = datum
    return result


def _same_native_value(left: Any, right: Any) -> bool:
    """Compare exact JSON values without Boolean/integer aliasing."""
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is bool and type(right) is bool and left is right
    if any(
        isinstance(value, float) and not math.isfinite(value) for value in (left, right)
    ):
        return False
    if isinstance(left, (int, Decimal)) or isinstance(right, (int, Decimal)):
        if not isinstance(left, (int, Decimal)) or not isinstance(
            right, (int, Decimal)
        ):
            return False
        a, b = Decimal(left), Decimal(right)
        return a.is_finite() and b.is_finite() and a == b
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            _same_native_value(left[k], right[k]) for k in left
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _same_native_value(a, b) for a, b in zip(left, right, strict=True)
        )
    return type(left) is type(right) and left == right


def materialize_public_observations(
    evidence: NeotomaEvidence,
    dataset_ids: tuple[int, ...],
    *,
    policy_bytes: bytes,
    capture_receipt_bytes: bytes,
    trusted_capture_sha256: str,
    public_responses: Mapping[int, bytes],
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    purpose: str = "swedish-observation-review",
) -> tuple[dict[int, InternalResult], dict[int, str]]:
    """Materialize independently corroborated public observations under CC BY.

    The caller must obtain the policy and capture receipt from trusted Neotoma
    HTTPS capture and independently pin the receipt digest. Byte hashes do not
    authenticate the original acquisition or the network capture. The return
    values are private source-level records, not a composite, map, release,
    terrestrial denominator, or scientific approval. Missing and changed public
    datasets remain refused. Any changed source snapshot or policy needs review.
    Correspondence verification reads retained custody material before the
    analytical callback; this is not a guard against every raw-source parse.
    """
    if purpose not in PRIVATE_COUNT_PURPOSES | {"swedish-observation-review"}:
        raise ValueError("Public observation purpose is not supported")
    if (
        not isinstance(dataset_ids, tuple)
        or not dataset_ids
        or any(type(i) is not int or i <= 0 for i in dataset_ids)
        or len(set(dataset_ids)) != len(dataset_ids)
    ):
        raise ValueError("A unique native dataset roster is required")
    if (
        purpose == CEREAL_SOURCE_CROSSWALK
        and set(dataset_ids) != CEREAL_CROSSWALK_DATASETS
    ):
        raise ValueError(
            "Cereal source crosswalk counts are confined to the two Krageholm profiles"
        )
    if sha256(policy_bytes).hexdigest() != _POLICY_SHA256:
        raise ValueError("Published Neotoma policy differs from the reviewed edition")
    if sha256(capture_receipt_bytes).hexdigest() != trusted_capture_sha256:
        raise ValueError("Public capture receipt differs from its trusted pin")
    capture = decode_neotoma_source(capture_receipt_bytes)
    if capture.get("policy_sha256") != _POLICY_SHA256:
        raise ValueError("Public capture is bound to another policy")
    entries = capture.get("results")
    if not isinstance(entries, list):
        raise ValueError("Public capture inventory is missing")
    if any(
        not isinstance(r, dict)
        or type(r.get("dataset_id")) is not int
        or r["dataset_id"] <= 0
        for r in entries
    ):
        raise ValueError("Public capture inventory contains invalid identities")
    by_id = {r["dataset_id"]: r for r in entries}
    if len(by_id) != len(entries):
        raise ValueError("Public capture inventory contains duplicate identities")
    evidence.assert_unchanged()
    snapshot = evidence.manifest()["source_snapshot_id"]
    if (
        not isinstance(snapshot, str)
        or not snapshot.startswith("sha256:")
        or len(snapshot) != 71
        or any(c not in "0123456789abcdef" for c in snapshot[7:])
    ):
        raise ValueError("Retained source snapshot is invalid")
    retained: dict[int, tuple[dict[str, Any], dict[str, Any]]] = {}
    for name, digest in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        raw = read_regular_file(evidence.raw_root / name, max_bytes=128 * 1024 * 1024)
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Retained source part changed")
        document = decode_neotoma_source(raw)
        for row in document["rows"]:
            dataset = native_dataset(row["site"])
            if (
                isinstance(dataset, dict)
                and type(dataset.get("datasetid")) is int
                and dataset["datasetid"] in dataset_ids
            ):
                identity = dataset["datasetid"]
                if identity in retained:
                    raise ValueError("Retained source has a duplicate dataset")
                retained[identity] = (row["site"], dataset)
    results: dict[int, InternalResult] = {}
    refusals: dict[int, str] = {}
    for identity in dataset_ids:
        entry, public, historic = (
            by_id.get(identity),
            public_responses.get(identity),
            retained.get(identity),
        )
        if (
            not isinstance(entry, dict)
            or not isinstance(public, bytes)
            or historic is None
        ):
            refusals[identity] = "source_or_public_capture_unavailable"
            continue
        if entry.get("result") == "unresolved":
            refusals[identity] = "current_public_download_unavailable"
            continue
        if (
            entry.get("url")
            != f"https://api.neotomadb.org/v2.0/data/downloads/{identity}"
            or entry.get("http_status") != 200
            or entry.get("response_sha256") != sha256(public).hexdigest()
        ):
            refusals[identity] = "public_capture_identity_differs"
            continue
        try:
            current_site, current = _dataset_response_with_site(public, identity)
            historic_site, historic_dataset = historic
            if _native_owner(current_site) != _native_owner(historic_site):
                refusals[identity] = "public_native_owner_differs"
                continue
            current_samples = _samples(current)
            if not _same_native_value(_samples(historic_dataset), current_samples):
                refusals[identity] = "source_observations_changed"
                continue
            dois = current.get("doi")
            if (
                current.get("database") != "European Pollen Database"
                or not isinstance(dois, list)
                or not dois
                or any(
                    not isinstance(doi, str)
                    or not doi.startswith("10.")
                    or doi != doi.strip()
                    for doi in dois
                )
            ):
                refusals[identity] = "constituent_database_or_doi_unresolved"
                continue
        except PublicDatasetIdentityError:
            refusals[identity] = "public_dataset_identity_differs"
            continue
        except (ValueError, KeyError, TypeError):
            refusals[identity] = "public_or_retained_source_invalid"
            continue
        try:
            results[identity] = _materialize_checked(
                identity,
                public,
                snapshot,
                trusted_capture_sha256,
                tuple(reviewer_records),
                dict(reviewer_context or {}),
                verify_reviewer,
                purpose,
            )
        except SourceUseRefusal:
            refusals[identity] = "review_decision_or_condition_refused"
    evidence.assert_unchanged()
    return results, refusals


def _materialize_checked(
    identity: int,
    public: bytes,
    snapshot: str,
    capture_sha256: str,
    reviewer_records: tuple[DecisionRecord, ...],
    reviewer_context: dict[str, str],
    verify_reviewer: DecisionVerifier | None,
    purpose: str = "swedish-observation-review",
) -> InternalResult:
    source = SourceIdentity(
        f"neotoma:dataset:{identity}",
        snapshot.removeprefix("sha256:"),
        sha256(public).hexdigest(),
    )
    plan = MaterializationPlan((source,), ("counts",), purpose)
    scopes: tuple[tuple[str, str], ...] = (
        ("counts", "analysis"),
        ("counts", "internal"),
    )
    if purpose in PRIVATE_COUNT_PURPOSES:
        scopes += (("counts", "derivative"), ("exports", "internal"))
    grants = tuple(
        PublishedLicenseGrant(
            f"neotoma-public:{identity}:{data_class}:{use}:{purpose}",
            "Neotoma Paleoecology Database",
            _POLICY_URL,
            _POLICY_SHA256,
            capture_sha256,
            UseRequest(source, data_class, use, purpose),
            (("attribution", "required"), ("license", "CC-BY-4.0")),
        )
        for data_class, use in scopes
    )

    def verify(grant: PublishedLicenseGrant) -> bool:
        return grant in grants and grant.evidence_sha256 == capture_sha256

    return materialize_internal(
        plan,
        reviewer_records,
        context={**reviewer_context, "license": "CC-BY-4.0", "attribution": "required"},
        verify=verify_reviewer,
        license_grants=grants,
        verify_license=verify,
        additional_requirements=(("counts", "derivative"), ("exports", "internal"))
        if purpose in PRIVATE_COUNT_PURPOSES
        else (),
        load_source=lambda _source: public,
        compute=lambda captured: _samples(
            _dataset_response(captured[source.native_key], identity)
        ),
    )
