"""Guard internal use of current public Neotoma observations against retained sources."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from hashlib import sha256
import json
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.collection.sources.neotoma.source_ownership.native_dataset import (
    native_dataset,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import SourceIdentity, UseRequest
from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    MaterializationPlan,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)

_POLICY_URL = "https://www.neotomadb.org/data/data-use-and-embargo-policy"
_POLICY_SHA256 = "ba75c8f22491f5b5e83a835f964aedea53b62e526cf6ea36bb10b376e774b3a4"
_PURPOSE = "swedish-observation-review"


def _dataset_response(raw: bytes, identity: int) -> dict[str, Any]:
    body = json.loads(raw, parse_float=Decimal)
    data = body.get("data") if isinstance(body, dict) else None
    if body.get("status") != "success" or not isinstance(data, list) or len(data) != 1:
        raise ValueError("Public response does not contain exactly one dataset")
    item = data[0]
    if not isinstance(item, dict) or not isinstance(item.get("site"), dict):
        raise ValueError("Public response lacks a site")
    dataset = native_dataset(item["site"])
    if not isinstance(dataset, dict) or dataset.get("datasetid") != identity:
        raise ValueError("Public response dataset identity differs")
    return dataset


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


def materialize_public_observations(
    evidence: NeotomaEvidence,
    dataset_ids: tuple[int, ...],
    *,
    policy_bytes: bytes,
    capture_receipt_bytes: bytes,
    trusted_capture_sha256: str,
    public_responses: Mapping[int, bytes],
) -> tuple[dict[int, InternalResult], dict[int, str]]:
    """Materialize independently corroborated public observations under CC BY.

    The caller must obtain the policy and capture receipt from trusted Neotoma
    HTTPS capture and independently pin the receipt digest. Byte hashes do not
    authenticate the original acquisition or the network capture. The return
    values are private source-level records, not a composite, map, release,
    terrestrial denominator, or scientific approval. Missing and changed public
    datasets remain refused. Any changed source snapshot or policy needs review.
    """
    if (
        not dataset_ids
        or len(set(dataset_ids)) != len(dataset_ids)
        or any(type(i) is not int or i <= 0 for i in dataset_ids)
    ):
        raise ValueError("A unique native dataset roster is required")
    if sha256(policy_bytes).hexdigest() != _POLICY_SHA256:
        raise ValueError("Published Neotoma policy differs from the reviewed edition")
    if sha256(capture_receipt_bytes).hexdigest() != trusted_capture_sha256:
        raise ValueError("Public capture receipt differs from its trusted pin")
    capture = json.loads(capture_receipt_bytes)
    if capture.get("policy_sha256") != _POLICY_SHA256:
        raise ValueError("Public capture is bound to another policy")
    entries = capture.get("results")
    if not isinstance(entries, list):
        raise ValueError("Public capture inventory is missing")
    by_id = {r.get("dataset_id"): r for r in entries if isinstance(r, dict)}
    if len(by_id) != len(entries):
        raise ValueError("Public capture inventory contains duplicate identities")
    evidence.assert_unchanged()
    snapshot = evidence.manifest()["source_snapshot_id"]
    if (
        not isinstance(snapshot, str)
        or not snapshot.startswith("sha256:")
        or len(snapshot) != 71
    ):
        raise ValueError("Retained source snapshot is invalid")
    retained: dict[int, dict[str, Any]] = {}
    for name, digest in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        raw = read_regular_file(evidence.raw_root / name, max_bytes=128 * 1024 * 1024)
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Retained source part changed")
        document = json.loads(raw, parse_float=Decimal)
        for row in document["rows"]:
            dataset = native_dataset(row["site"])
            if isinstance(dataset, dict) and dataset.get("datasetid") in dataset_ids:
                identity = dataset["datasetid"]
                if identity in retained:
                    raise ValueError("Retained source has a duplicate dataset")
                retained[identity] = dataset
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
            current = _dataset_response(public, identity)
            current_samples = _samples(current)
            if _samples(historic) != current_samples:
                refusals[identity] = "source_observations_changed"
                continue
            if current.get("database") != "European Pollen Database" or not current.get(
                "doi"
            ):
                refusals[identity] = "constituent_database_or_doi_unresolved"
                continue
        except (ValueError, KeyError, TypeError):
            refusals[identity] = "public_or_retained_source_invalid"
            continue
        results[identity] = _materialize_checked(
            identity, public, snapshot, trusted_capture_sha256
        )
    evidence.assert_unchanged()
    return results, refusals


def _materialize_checked(
    identity: int, public: bytes, snapshot: str, capture_sha256: str
) -> InternalResult:
    source = SourceIdentity(
        f"neotoma:dataset:{identity}",
        snapshot.removeprefix("sha256:"),
        sha256(public).hexdigest(),
    )
    plan = MaterializationPlan((source,), ("counts",), _PURPOSE)
    grants = tuple(
        PublishedLicenseGrant(
            f"neotoma-public:{identity}:{use}",
            "Neotoma Paleoecology Database",
            _POLICY_URL,
            _POLICY_SHA256,
            capture_sha256,
            UseRequest(source, "counts", use, _PURPOSE),
            (("license", "CC-BY-4.0"),),
        )
        for use in ("analysis", "internal")
    )

    def verify(grant: PublishedLicenseGrant) -> bool:
        return grant in grants and grant.evidence_sha256 == capture_sha256

    return materialize_internal(
        plan,
        (),
        context={"license": "CC-BY-4.0"},
        verify=None,
        license_grants=grants,
        verify_license=verify,
        load_source=lambda _source: public,
        compute=lambda captured: _samples(
            _dataset_response(captured[source.native_key], identity)
        ),
    )
