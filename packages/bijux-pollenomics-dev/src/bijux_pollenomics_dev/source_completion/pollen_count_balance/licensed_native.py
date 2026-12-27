"""Materialize scoped native count details under current or historical licences."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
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

from ..swedish_source_use.historical_neotoma import (
    REVIEWED_DATACITE,
    assess_historical_license,
)
from ..swedish_source_use.neotoma_json import decode_neotoma_source
from ..swedish_source_use.neotoma_public import (
    _POLICY_SHA256,
    _POLICY_URL,
    _dataset_response,
    _same_native_value,
    _samples,
)
from ..swedish_source_use.profile_support import extend_sample_support, latitude_band
from ..swedish_source_use.purposes import (
    NATIVE_COUNT_DETAIL_PURPOSES,
    OBSERVED_PROFILES,
)
from .access import CountAccess

# These are current-correspondence dispositions, not grants for historical use.
_CURRENT_REFUSAL_CATEGORIES = {
    "source_or_public_capture_unavailable": "capture_unavailable",
    "current_public_download_unavailable": "capture_unavailable",
    "public_capture_identity_differs": "capture_identity_mismatch",
    "public_dataset_identity_differs": "native_identity_mismatch",
    "public_native_owner_differs": "native_owner_mismatch",
    "source_observations_changed": "source_content_differs",
    "constituent_database_or_doi_unresolved": "source_identity_unresolved",
    "public_or_retained_source_invalid": "malformed_source_evidence",
    "review_decision_or_condition_refused": "use_denied_or_unverified",
}


def count_metadata(
    site: dict[str, Any], identity: int, *, include_site_name: bool = False
) -> dict[str, Any]:
    """Select attribution, method notes and physical sample support, never ages or geography."""
    dataset, unit = native_dataset(site), site.get("collectionunit")
    if (
        not isinstance(dataset, dict)
        or not isinstance(unit, dict)
        or dataset.get("datasetid") != identity
    ):
        raise ValueError("Native count metadata owner differs")
    if any(
        type(value) is not int or value <= 0
        for value in (site.get("siteid"), unit.get("collectionunitid"))
    ):
        raise ValueError("Native count metadata owner is invalid")
    roster = _samples(dataset)

    def field(row: dict[str, Any], name: str) -> dict[str, Any]:
        value = row.get(name)
        if name in {"datasetpi", "sampleanalyst"} and value is not None:
            if not isinstance(value, list) or any(
                not isinstance(person, dict) for person in value
            ):
                raise ValueError("Native attribution is not an identified person list")
            value = [
                {
                    key: {"present": key in person, "value": person.get(key)}
                    for key in (
                        "contactid",
                        "contactname",
                        "initials",
                        "firstname",
                        "familyname",
                    )
                }
                for person in value
            ]
        if name == "datasetnotes" and value is not None and not isinstance(value, str):
            raise ValueError("Native method note is not source text")
        return {"present": name in row, "value": value}

    site_name = site.get("sitename")
    if include_site_name and site_name is not None and not isinstance(site_name, str):
        raise ValueError("Native site name is invalid")
    return {
        **(
            {"site_name": {"present": "sitename" in site, "value": site_name}}
            if include_site_name
            else {}
        ),
        "dataset_id": identity,
        "site_id": site["siteid"],
        "collection_unit_id": unit["collectionunitid"],
        "dataset": {
            name: field(dataset, name)
            for name in (
                "doi",
                "database",
                "datasetpi",
                "datasetnotes",
                "datasetname",
                "datasettype",
            )
        },
        "samples": {
            str(row["sampleid"]): {
                name: field(row, name)
                for name in (
                    "depth",
                    "depthunits",
                    "depthunit",
                    "depth_unit",
                    "depth_units",
                    "thickness",
                    "thicknessunits",
                    "analysisunitid",
                    "sampleanalyst",
                )
            }
            for row in dataset["samples"]
            if row["sampleid"] in roster
        },
        "scope": "source-reported support; no chronology, coordinate, measured precision or denominator admission",
    }


def _metadata_projection(
    site: dict[str, Any], identity: int, *, purpose: str, include_site_name: bool
) -> dict[str, Any]:
    """Compare and materialize the same purpose-qualified metadata fields."""
    metadata = count_metadata(site, identity, include_site_name=include_site_name)
    return (
        extend_sample_support(metadata, site)
        if purpose == OBSERVED_PROFILES
        else metadata
    )


def _materialize(
    raw: bytes,
    row_index: int,
    identity: int,
    snapshot: str,
    *,
    data_class: str,
    purpose: str,
    authority_sha256: str,
    reviewer_records: Sequence[DecisionRecord],
    reviewer_context: Mapping[str, str],
    verify_reviewer: DecisionVerifier | None,
    public_response: bool = False,
    include_site_name: bool = False,
) -> InternalResult:
    source = SourceIdentity(
        f"neotoma:dataset:{identity}",
        snapshot.removeprefix("sha256:"),
        sha256(raw).hexdigest(),
    )
    plan = MaterializationPlan((source,), (data_class,), purpose)
    scopes = (
        (data_class, "analysis"),
        (data_class, "internal"),
        (data_class, "derivative"),
        ("exports", "internal"),
    )
    grants = tuple(
        PublishedLicenseGrant(
            f"neotoma-native:{identity}:{kind}:{use}:{purpose}",
            "Neotoma Paleoecology Database",
            _POLICY_URL,
            _POLICY_SHA256,
            authority_sha256,
            UseRequest(source, kind, use, purpose),
            (("attribution", "required"), ("license", "CC-BY-4.0")),
        )
        for kind, use in scopes
    )

    def compute(captured: Mapping[str, bytes]) -> Any:
        body = decode_neotoma_source(captured[source.native_key])
        if public_response:
            _dataset_response(captured[source.native_key], identity)
        site = (
            body["data"][0]["site"]
            if public_response
            else body["rows"][row_index]["site"]
        )
        dataset = native_dataset(site)
        if (
            not isinstance(dataset, dict)
            or type(dataset.get("datasetid")) is not int
            or dataset["datasetid"] != identity
        ):
            raise ValueError("Captured native source identity differs")
        return (
            _samples(dataset)
            if data_class == "counts"
            else latitude_band(site)
            if data_class == "coordinates"
            else _metadata_projection(
                site, identity, purpose=purpose, include_site_name=include_site_name
            )
        )

    return materialize_internal(
        plan,
        reviewer_records,
        context={**reviewer_context, "attribution": "required", "license": "CC-BY-4.0"},
        verify=verify_reviewer,
        license_grants=grants,
        verify_license=lambda grant: grant in grants,
        additional_requirements=((data_class, "derivative"), ("exports", "internal")),
        load_source=lambda _source: raw,
        compute=compute,
    )


def materialize_count_details(
    evidence: NeotomaEvidence,
    access: CountAccess,
    *,
    historical_records: Path | None = None,
    include_site_name: bool = False,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> CountAccess:
    """Keep current correspondence and dated historical licence bases separate.

    Source custody parsing identifies native owners before authorisation; only
    a successful generic source-use boundary extracts counts or method/support
    fields for computation. Captured parts may contain excluded fields, but no
    raw coordinate, age or unrestricted source export is returned. The observed
    profile purpose may separately authorize a coarse latitude band.
    """
    if access.purpose not in NATIVE_COUNT_DETAIL_PURPOSES:
        raise ValueError("Native count purpose is not supported")
    if access.metadata or access.qualifications:
        raise ValueError("A fresh current public count access assessment is required")
    captured_context = dict(access._reviewer_context)
    if any(
        key in (reviewer_context or {}) and (reviewer_context or {})[key] != value
        for key, value in captured_context.items()
    ):
        raise ValueError("Captured reviewer context changed during materialization")
    reviewer_context = {**captured_context, **(reviewer_context or {})}
    supplied_verifier = verify_reviewer
    captured_verifier = access._verify_reviewer
    captured_records = access._reviewer_records
    reviewer_records = captured_records + tuple(
        record for record in reviewer_records if record not in captured_records
    )

    def verify_bound_reviewer(record: DecisionRecord) -> bool:
        verifier = (
            captured_verifier if record in captured_records else supplied_verifier
        )
        return verifier is not None and verifier(record) is True

    verify_reviewer = verify_bound_reviewer
    evidence.assert_unchanged()
    access.assert_unchanged()
    manifest = evidence.manifest()
    snapshot = manifest["source_snapshot_id"]
    manifest_path = evidence.raw_root / "manifest.json"
    manifest_bytes = read_regular_file(manifest_path, max_bytes=8 * 1024 * 1024)
    raw_manifest = decode_neotoma_source(manifest_bytes)
    permitted, refusals = dict(access.permitted), dict(access.refusals)
    metadata: dict[int, InternalResult] = {}
    qualifications: dict[int, dict[str, Any]] = {}
    files = list(access.files)
    by_path = dict(files)
    public = {int(path.stem): raw for path, raw in files if path.stem.isdecimal()}
    roster = set(permitted) | set(refusals)
    found: set[int] = set()
    for name, expected in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        raw = read_regular_file(evidence.raw_root / name, max_bytes=128 * 1024 * 1024)
        if sha256(raw).hexdigest() != expected:
            raise ValueError(
                "Native source part changed before licensed materialization"
            )
        for row_index, entry in enumerate(decode_neotoma_source(raw)["rows"]):
            site = entry["site"]
            dataset = native_dataset(site)
            if not isinstance(dataset, dict) or dataset.get("datasetid") not in roster:
                continue
            identity = dataset["datasetid"]
            if type(identity) is not int or identity in found:
                raise ValueError("Native count source roster is ambiguous")
            unit = site.get("collectionunit")
            if not isinstance(unit, dict):
                raise ValueError("Native count source owner is invalid")
            try:
                site_id = positive_native_id(site.get("siteid"))
                unit_id = positive_native_id(unit.get("collectionunitid"))
            except ValueError as error:
                raise ValueError("Native count source owner is invalid") from error
            found.add(identity)
            qualification: dict[str, Any] = {
                "current_public_status": "corroborated"
                if identity in permitted
                else refusals[identity],
                "original_http_acquisition": "not_authenticated",
                "retained_payload_version": "not_provided_by_source",
                "license_basis": "unresolved",
                "retained_source_snapshot": snapshot,
                "retained_source_part_sha256": expected,
                "retained_native_owner": {
                    "site_id": site_id,
                    "collection_unit_id": unit_id,
                    "dataset_id": identity,
                },
                "current_response_sha256": (
                    sha256(public[identity]).hexdigest() if identity in public else None
                ),
                "current_capture_sha256": access.capture_sha256,
            }
            qualifications[identity] = qualification
            current_refusal = refusals.get(identity)
            if current_refusal is not None:
                category = _CURRENT_REFUSAL_CATEGORIES.get(
                    current_refusal, "unrecognized_refusal"
                )
                qualification["current_public_refusal_category"] = category
                if category in {"use_denied_or_unverified", "unrecognized_refusal"}:
                    qualification["count_status"] = current_refusal
                    continue
            authority_sha = access.capture_sha256
            metadata_matches = True
            if identity in permitted:
                try:
                    permitted[identity] = _materialize(
                        public[identity],
                        0,
                        identity,
                        snapshot,
                        data_class="counts",
                        purpose=access.purpose,
                        authority_sha256=authority_sha,
                        reviewer_records=reviewer_records,
                        reviewer_context=reviewer_context or {},
                        verify_reviewer=verify_reviewer,
                        public_response=True,
                    )
                except SourceUseRefusal:
                    permitted.pop(identity)
                    refusals[identity] = "review_decision_or_condition_refused"
                    qualification["count_status"] = (
                        "review_decision_or_condition_refused"
                    )
                    continue
                qualification["count_status"] = "permitted"
                qualification["license_basis"] = "current_public_correspondence"
                current_body = decode_neotoma_source(public[identity])
                current_site = current_body["data"][0]["site"]
                try:
                    same_metadata = _same_native_value(
                        _metadata_projection(
                            site,
                            identity,
                            purpose=access.purpose,
                            include_site_name=include_site_name,
                        ),
                        _metadata_projection(
                            current_site,
                            identity,
                            purpose=access.purpose,
                            include_site_name=include_site_name,
                        ),
                    )
                except (ValueError, KeyError, TypeError):
                    qualification["metadata_status"] = "source_metadata_invalid"
                    metadata_matches = False
                else:
                    if not same_metadata:
                        qualification["metadata_status"] = "current_metadata_differs"
                        metadata_matches = False
                qualification["license_basis"] = "current_public_correspondence"
            elif historical_records is not None and identity in REVIEWED_DATACITE:
                try:
                    paths = tuple(
                        historical_records / f"datacite-{identity}-{index}.json"
                        for index in (0, 1)
                    )
                    captured = tuple(
                        read_regular_file(path, max_bytes=8 * 1024 * 1024)
                        for path in paths
                    )
                    licence = assess_historical_license(
                        identity,
                        dataset.get("doi"),
                        (captured[0], captured[1]),
                        declared_source_date=raw_manifest["generated_on"],
                    )
                    files.extend(zip(paths, captured, strict=True))
                    authority_sha = licence.evidence_sha256
                    qualification.update(
                        license_basis="reviewed_dated_historical_doi_licence",
                        historical_license_records=licence.records,
                    )
                except (ValueError, FileNotFoundError, KeyError, TypeError):
                    qualification["metadata_status"] = "historical_license_unresolved"
                    continue
            else:
                continue
            if identity not in permitted:
                try:
                    permitted[identity] = _materialize(
                        raw,
                        row_index,
                        identity,
                        snapshot,
                        data_class="counts",
                        purpose=access.purpose,
                        authority_sha256=authority_sha,
                        reviewer_records=reviewer_records,
                        reviewer_context=reviewer_context or {},
                        verify_reviewer=verify_reviewer,
                    )
                    refusals.pop(identity)
                except SourceUseRefusal:
                    refusals[identity] = "review_decision_or_condition_refused"
                    qualification["count_status"] = (
                        "review_decision_or_condition_refused"
                    )
                    continue
            qualification["count_status"] = "permitted"
            if metadata_matches:
                try:
                    metadata[identity] = _materialize(
                        public[identity] if identity in access.permitted else raw,
                        row_index,
                        identity,
                        snapshot,
                        data_class="metadata",
                        purpose=access.purpose,
                        authority_sha256=authority_sha,
                        reviewer_records=reviewer_records,
                        reviewer_context=reviewer_context or {},
                        verify_reviewer=verify_reviewer,
                        public_response=identity in access.permitted,
                        include_site_name=include_site_name,
                    )
                    qualification["metadata_status"] = "permitted"
                except SourceUseRefusal:
                    qualification["metadata_status"] = (
                        "review_decision_or_condition_refused"
                    )
                except (ValueError, KeyError, TypeError):
                    qualification["metadata_status"] = "source_metadata_invalid"
            if access.purpose == OBSERVED_PROFILES:
                # Spatial permission is independent of both counts and method support.
                # Compare the entire geometry before reducing it to a coarse band.
                if identity in access.permitted and not _same_native_value(
                    site.get("geography"), current_site.get("geography")
                ):
                    qualification["latitude_band"] = {
                        "band": "unresolved",
                        "reason": "current_geography_differs",
                    }
                    continue
                try:
                    spatial = _materialize(
                        public[identity] if identity in access.permitted else raw,
                        row_index,
                        identity,
                        snapshot,
                        data_class="coordinates",
                        purpose=access.purpose,
                        authority_sha256=authority_sha,
                        reviewer_records=reviewer_records,
                        reviewer_context=reviewer_context or {},
                        verify_reviewer=verify_reviewer,
                        public_response=identity in access.permitted,
                    )
                    qualification["latitude_band"] = spatial.value
                    qualification["coordinate_authorities"] = [
                        asdict(item) for item in spatial.authorities
                    ]
                except SourceUseRefusal:
                    qualification["latitude_band"] = {
                        "band": "unresolved",
                        "reason": "coordinate_use_refused",
                    }
    if found != roster:
        raise ValueError("Native count source roster is incomplete")
    # Preserve all captured authority bytes, including the independent raw manifest.
    if manifest_path not in by_path:
        files.append((manifest_path, manifest_bytes))
    result = CountAccess(
        permitted,
        refusals,
        tuple(files),
        access.capture_sha256,
        metadata,
        qualifications,
        access.purpose,
        access._reviewer_records,
        access._reviewer_context,
        access._verify_reviewer,
    )
    evidence.assert_unchanged()
    result.assert_unchanged()
    return result
