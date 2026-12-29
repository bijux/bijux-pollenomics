"""Guard a bounded chronology-field use against matching public source values."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
from pathlib import Path
from typing import Any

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

from .historical_neotoma import REVIEWED_DATACITE, assess_historical_license
from .neotoma_json import decode_neotoma_source
from .neotoma_public import (
    _POLICY_SHA256,
    _POLICY_URL,
    _dataset_response,
    _same_native_value,
)
from .purposes import (
    CEREAL_REPORTING_WINDOWS,
    CHRONOLOGY_SCENARIOS,
    CURRENT_CHRONOLOGY_PURPOSES,
    HISTORICAL_CHRONOLOGY_PURPOSES,
)

_PURPOSE = "swedish-chronology-review"


def _contains_geography(value: Any) -> bool:
    """Refuse selected nested fields carrying geographic coordinates."""
    if isinstance(value, dict):
        return any(
            str(key).casefold()
            in {"coordinates", "geography", "latitude", "longitude", "gpslocation"}
            or _contains_geography(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_geography(item) for item in value)
    return False


def _fields(
    site: dict[str, Any],
    identity: int,
    selected: tuple[int, ...],
    *,
    include_default_reference: bool = False,
) -> dict[str, Any]:
    unit = site.get("collectionunit")
    dataset = native_dataset(site)
    if (
        not isinstance(unit, dict)
        or not isinstance(dataset, dict)
        or type(site.get("siteid")) is not int
        or site["siteid"] <= 0
        or type(unit.get("collectionunitid")) is not int
        or unit["collectionunitid"] <= 0
        or type(dataset.get("datasetid")) is not int
        or dataset["datasetid"] != identity
    ):
        raise ValueError("Native chronology owner identity differs")
    samples = dataset.get("samples")
    if not isinstance(samples, list):
        raise ValueError("Native sample roster is missing")
    indexed: dict[int, dict[str, Any]] = {}
    for row in samples:
        if (
            not isinstance(row, dict)
            or type(row.get("sampleid")) is not int
            or row["sampleid"] <= 0
            or row["sampleid"] in indexed
        ):
            raise ValueError("Native sample identity is invalid")
        indexed[row["sampleid"]] = row
    if any(sample not in indexed for sample in selected):
        raise ValueError("Selected chronology sample is missing")

    # Keep omission distinct from an explicitly null source value.
    def field(row: dict[str, Any], name: str) -> dict[str, Any]:
        return {"present": name in row, "value": row.get(name)}

    selected_fields = {
        "site_id": site["siteid"],
        "collection_unit_id": unit["collectionunitid"],
        "dataset_id": identity,
        "collection_date": field(unit, "colldate"),
        "chronologies": field(unit, "chronologies"),
        "sample_ages": {
            str(sample): field(indexed[sample], "ages") for sample in selected
        },
        "sample_support": {
            str(sample): {
                name: field(indexed[sample], name)
                for name in ("depth", "thickness", "analysisunitid")
            }
            for sample in selected
        },
    }

    if include_default_reference:
        selected_fields["collection_unit_default_chronology"] = field(
            unit, "defaultchronology"
        )
    if _contains_geography(selected_fields):
        raise ValueError("Chronology source fields contain geographic coordinates")
    return selected_fields


def _current_fields(
    raw: bytes,
    identity: int,
    selected: tuple[int, ...],
    *,
    include_default_reference: bool = False,
) -> dict[str, Any]:
    _dataset_response(raw, identity)
    body = decode_neotoma_source(raw)
    return _fields(
        body["data"][0]["site"],
        identity,
        selected,
        include_default_reference=include_default_reference,
    )


def materialize_public_chronology(
    evidence: NeotomaEvidence,
    targets: Mapping[int, tuple[int, ...]],
    *,
    policy_bytes: bytes,
    capture_receipt_bytes: bytes,
    trusted_capture_sha256: str,
    public_responses: Mapping[int, bytes],
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    purpose: str = "swedish-chronology-review",
    include_default_reference: bool = False,
) -> tuple[dict[int, InternalResult], dict[int, str]]:
    """Allow matched selected ages, sample support, unit models and collection dates internally.

    The caller owns and independently pins the selected-sample roster and HTTPS
    capture. This comparison reads retained custody before analytical callbacks.
    It excludes geography, unselected ages, public export, and scientific model
    selection; content hashes do not authenticate original acquisition.
    """
    if type(include_default_reference) is not bool:
        raise ValueError("Unit-reference assessment flag must be Boolean")
    if include_default_reference and purpose != CHRONOLOGY_SCENARIOS:
        raise ValueError("Unit-reference assessment requires the scenario purpose")
    if purpose == CEREAL_REPORTING_WINDOWS and set(targets) != {19913}:
        raise ValueError("Cereal reporting-window review is confined to dataset 19913")
    if purpose not in CURRENT_CHRONOLOGY_PURPOSES:
        raise ValueError("Chronology purpose is not supported")
    if not targets or any(
        type(k) is not int
        or k <= 0
        or not isinstance(v, tuple)
        or not v
        or any(type(s) is not int or s <= 0 for s in v)
        or len(set(v)) != len(v)
        for k, v in targets.items()
    ):
        raise ValueError(
            "Unique native dataset and selected sample identities are required"
        )
    if (
        sha256(policy_bytes).hexdigest() != _POLICY_SHA256
        or sha256(capture_receipt_bytes).hexdigest() != trusted_capture_sha256
    ):
        raise ValueError("Policy or public capture differs from its trusted pin")
    capture = decode_neotoma_source(capture_receipt_bytes)
    entries = capture.get("results")
    if (
        capture.get("policy_sha256") != _POLICY_SHA256
        or not isinstance(entries, list)
        or any(
            not isinstance(r, dict)
            or type(r.get("dataset_id")) is not int
            or r["dataset_id"] <= 0
            for r in entries
        )
    ):
        raise ValueError("Public capture inventory is invalid")
    by_id = {r["dataset_id"]: r for r in entries}
    if len(by_id) != len(entries):
        raise ValueError("Public capture dataset identities are duplicated")
    evidence.assert_unchanged()
    snapshot = evidence.manifest()["source_snapshot_id"]
    if (
        not isinstance(snapshot, str)
        or len(snapshot) != 71
        or not snapshot.startswith("sha256:")
        or any(c not in "0123456789abcdef" for c in snapshot[7:])
    ):
        raise ValueError("Retained source snapshot is invalid")
    sites: dict[int, dict[str, Any]] = {}
    for name, digest in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        raw = read_regular_file(evidence.raw_root / name, max_bytes=128 * 1024 * 1024)
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Retained source part changed")
        for row in decode_neotoma_source(raw)["rows"]:
            site = row["site"]
            dataset = native_dataset(site)
            if (
                isinstance(dataset, dict)
                and type(dataset.get("datasetid")) is int
                and dataset["datasetid"] in targets
            ):
                key = dataset["datasetid"]
                if key in sites:
                    raise ValueError("Retained source has a duplicate dataset")
                sites[key] = site
    results: dict[int, InternalResult] = {}
    refusals: dict[int, str] = {}
    for identity, selected in targets.items():
        entry, public, historical = (
            by_id.get(identity),
            public_responses.get(identity),
            sites.get(identity),
        )
        if (
            not isinstance(entry, dict)
            or not isinstance(public, bytes)
            or historical is None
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
            dataset = _dataset_response(public, identity)
            dois = dataset.get("doi")
            if (
                dataset.get("database") != "European Pollen Database"
                or not isinstance(dois, list)
                or not dois
                or any(
                    not isinstance(d, str) or not d.startswith("10.") or d != d.strip()
                    for d in dois
                )
            ):
                raise ValueError("Constituent database or DOI is unresolved")
            if not _same_native_value(
                _fields(
                    historical,
                    identity,
                    selected,
                    include_default_reference=include_default_reference,
                ),
                _current_fields(
                    public,
                    identity,
                    selected,
                    include_default_reference=include_default_reference,
                ),
            ):
                refusals[identity] = "selected_chronology_or_owner_changed"
                continue
            results[identity] = _materialize_checked(
                identity,
                selected,
                public,
                snapshot,
                trusted_capture_sha256,
                tuple(reviewer_records),
                dict(reviewer_context or {}),
                verify_reviewer,
                purpose,
                include_default_reference,
            )
        except SourceUseRefusal:
            refusals[identity] = "review_decision_or_condition_refused"
        except (ValueError, KeyError, TypeError):
            refusals[identity] = "public_or_retained_source_invalid"
    evidence.assert_unchanged()
    return results, refusals


def _materialize_checked(
    identity: int,
    selected: tuple[int, ...],
    public: bytes,
    snapshot: str,
    capture_sha256: str,
    records: tuple[DecisionRecord, ...],
    context: dict[str, str],
    reviewer: DecisionVerifier | None,
    purpose: str,
    include_default_reference: bool,
) -> InternalResult:
    source = SourceIdentity(
        f"neotoma:dataset:{identity}",
        snapshot.removeprefix("sha256:"),
        sha256(public).hexdigest(),
    )
    plan = MaterializationPlan((source,), ("chronology", "metadata"), purpose)
    scopes = tuple(
        (kind, use)
        for kind in ("chronology", "metadata")
        for use in ("analysis", "internal", "derivative")
    ) + (("exports", "internal"),)
    grants = tuple(
        PublishedLicenseGrant(
            f"neotoma-public:{identity}:{kind}:{use}:{purpose}",
            "Neotoma Paleoecology Database",
            _POLICY_URL,
            _POLICY_SHA256,
            capture_sha256,
            UseRequest(source, kind, use, purpose),
            (("attribution", "required"), ("license", "CC-BY-4.0")),
        )
        for kind, use in scopes
    )

    def verify(grant: PublishedLicenseGrant) -> bool:
        return grant in grants and grant.evidence_sha256 == capture_sha256

    return materialize_internal(
        plan,
        records,
        context={**context, "license": "CC-BY-4.0", "attribution": "required"},
        verify=reviewer,
        license_grants=grants,
        verify_license=verify,
        additional_requirements=(
            ("chronology", "derivative"),
            ("metadata", "derivative"),
            ("exports", "internal"),
        ),
        load_source=lambda _source: public,
        compute=lambda captured: _current_fields(
            captured[source.native_key],
            identity,
            selected,
            include_default_reference=include_default_reference,
        ),
    )


def materialize_historical_chronology(
    evidence: NeotomaEvidence,
    targets: Mapping[int, tuple[int, ...]],
    *,
    historical_records: Path,
    purpose: str,
    include_default_reference: bool = False,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> tuple[dict[int, InternalResult], dict[int, str]]:
    """Use selected historical ages under source-specific, dated DOI licences.

    Only explicitly reviewed native datasets and selected samples are covered.
    Historical licence correspondence does not establish original acquisition,
    current availability, scientific model selection or public release.
    """
    if type(include_default_reference) is not bool:
        raise ValueError("Unit-reference assessment flag must be Boolean")
    if include_default_reference and purpose != CHRONOLOGY_SCENARIOS:
        raise ValueError("Unit-reference assessment requires the scenario purpose")
    if purpose not in HISTORICAL_CHRONOLOGY_PURPOSES:
        raise ValueError("Historical chronology purpose is not supported")
    if not targets or any(
        type(identity) is not int
        or identity <= 0
        or not isinstance(samples, tuple)
        or not samples
        or any(type(sample) is not int or sample <= 0 for sample in samples)
        or len(set(samples)) != len(samples)
        for identity, samples in targets.items()
    ):
        raise ValueError("Unique native dataset and sample identities are required")
    evidence.assert_unchanged()
    snapshot = evidence.manifest().get("source_snapshot_id")
    if (
        not isinstance(snapshot, str)
        or len(snapshot) != 71
        or not snapshot.startswith("sha256:")
        or any(c not in "0123456789abcdef" for c in snapshot[7:])
    ):
        raise ValueError("Retained source snapshot is invalid")
    raw_manifest = read_regular_file(
        evidence.raw_root / "manifest.json", max_bytes=8 * 1024 * 1024
    )
    if sha256(raw_manifest).hexdigest() != dict(evidence.raw_files).get(
        "manifest.json"
    ):
        raise ValueError("Raw source manifest changed")
    source_date = decode_neotoma_source(raw_manifest).get("generated_on")
    if not isinstance(source_date, str):
        raise ValueError("Retained source date is unavailable")
    candidates: dict[int, tuple[bytes, int, object]] = {}
    for name, digest in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        raw = read_regular_file(evidence.raw_root / name, max_bytes=128 * 1024 * 1024)
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Retained source part changed")
        for index, row in enumerate(decode_neotoma_source(raw)["rows"]):
            dataset = native_dataset(row["site"])
            identity = dataset.get("datasetid") if isinstance(dataset, dict) else None
            if (
                isinstance(dataset, dict)
                and type(identity) is int
                and identity in targets
            ):
                if identity in candidates:
                    raise ValueError("Retained source has a duplicate dataset")
                candidates[identity] = (raw, index, dataset.get("doi"))
    results: dict[int, InternalResult] = {}
    refusals: dict[int, str] = {}
    for target_id, samples in targets.items():
        if target_id not in candidates or target_id not in REVIEWED_DATACITE:
            refusals[target_id] = "historical_licence_or_source_unavailable"
            continue
        raw, index, dois = candidates[target_id]
        try:
            records = tuple(
                read_regular_file(
                    historical_records / f"datacite-{target_id}-{i}.json",
                    max_bytes=8 * 1024 * 1024,
                )
                for i in (0, 1)
            )
            licence = assess_historical_license(
                target_id,
                dois,
                (records[0], records[1]),
                declared_source_date=source_date,
            )
            source = SourceIdentity(
                f"neotoma:dataset:{target_id}", snapshot[7:], sha256(raw).hexdigest()
            )
            plan = MaterializationPlan((source,), ("chronology", "metadata"), purpose)
            scopes = tuple(
                (kind, use)
                for kind in ("chronology", "metadata")
                for use in ("analysis", "internal", "derivative")
            ) + (("exports", "internal"),)
            grants = tuple(
                PublishedLicenseGrant(
                    f"neotoma-historical:{target_id}:{kind}:{use}:{purpose}",
                    "Neotoma Paleoecology Database",
                    _POLICY_URL,
                    _POLICY_SHA256,
                    licence.evidence_sha256,
                    UseRequest(source, kind, use, purpose),
                    (("attribution", "required"), ("license", "CC-BY-4.0")),
                )
                for kind, use in scopes
            )

            def compute(
                captured: Mapping[str, bytes],
                key: str = source.native_key,
                row_index: int = index,
                dataset_id: int = target_id,
                roster: tuple[int, ...] = samples,
            ) -> dict[str, Any]:
                body = decode_neotoma_source(captured[key])
                return _fields(
                    body["rows"][row_index]["site"],
                    dataset_id,
                    roster,
                    include_default_reference=include_default_reference,
                )

            def verify_grant(
                grant: PublishedLicenseGrant,
                approved: tuple[PublishedLicenseGrant, ...] = grants,
            ) -> bool:
                return grant in approved

            def load(_source: SourceIdentity, data: bytes = raw) -> bytes:
                return data

            results[target_id] = materialize_internal(
                plan,
                reviewer_records,
                context={
                    **dict(reviewer_context or {}),
                    "license": "CC-BY-4.0",
                    "attribution": "required",
                },
                verify=verify_reviewer,
                license_grants=grants,
                verify_license=verify_grant,
                additional_requirements=(
                    ("chronology", "derivative"),
                    ("metadata", "derivative"),
                    ("exports", "internal"),
                ),
                load_source=load,
                compute=compute,
            )
        except SourceUseRefusal:
            refusals[target_id] = "review_decision_or_condition_refused"
        except (ValueError, KeyError, TypeError, OSError):
            refusals[target_id] = "historical_licence_or_source_invalid"
    evidence.assert_unchanged()
    return results, refusals


def materialize_selected_chronology(
    evidence: NeotomaEvidence,
    targets: Mapping[int, tuple[int, ...]],
    *,
    policy_bytes: bytes,
    capture_receipt_bytes: bytes,
    trusted_capture_sha256: str,
    public_responses: Mapping[int, bytes],
    historical_records: Path,
    purpose: str,
    include_default_reference: bool = False,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> tuple[dict[int, InternalResult], dict[int, str]]:
    """Use reviewed historical editions only when the current capture is unavailable.

    A reviewer or condition refusal, source mismatch, or malformed current
    response is never bypassed through another source identity.
    """
    current, refusals = materialize_public_chronology(
        evidence,
        targets,
        policy_bytes=policy_bytes,
        capture_receipt_bytes=capture_receipt_bytes,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        purpose=purpose,
        include_default_reference=include_default_reference,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    fallback = {
        identity: targets[identity]
        for identity, reason in refusals.items()
        if reason
        in {
            "current_public_download_unavailable",
            "source_or_public_capture_unavailable",
        }
    }
    if fallback and purpose in HISTORICAL_CHRONOLOGY_PURPOSES:
        historical, historical_refusals = materialize_historical_chronology(
            evidence,
            fallback,
            historical_records=historical_records,
            purpose=purpose,
            include_default_reference=include_default_reference,
            reviewer_records=reviewer_records,
            reviewer_context=reviewer_context,
            verify_reviewer=verify_reviewer,
        )
        for identity in fallback:
            refusals.pop(identity)
        current.update(historical)
        refusals.update(historical_refusals)
    return current, refusals
