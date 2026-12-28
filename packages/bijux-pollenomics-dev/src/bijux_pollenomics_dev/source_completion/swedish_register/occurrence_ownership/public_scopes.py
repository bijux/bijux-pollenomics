"""Assess exact current public editions for separate private occurrence uses."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
import re
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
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

from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from ...swedish_source_use.neotoma_public import (
    _POLICY_SHA256,
    _POLICY_URL,
    _dataset_response_with_site,
)
from .country_boundary import CountryBoundary
from .policy_time import require_reviewed_policy_time
from .source_frame import declare_source_frame

METADATA_PURPOSE = "swedish-source-occurrence-metadata-review"
COUNTRY_PURPOSE = "swedish-source-occurrence-country-derivation"
_RESTRICTION_FIELDS = frozenset(
    {"embargo", "embargoed", "embargo_until", "restricted", "access_restriction"}
)


@dataclass(frozen=True)
class PublicScopes:
    """Separate source-use outcomes; unavailable data are never loaded."""

    dataset_id: int
    metadata_status: str
    metadata: InternalResult | None
    country_status: str
    country: InternalResult | None
    capture_sha256: str


def _entry(receipt: Mapping[str, Any], identity: int) -> dict[str, Any] | None:
    rows = receipt.get("results")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Public capture receipt lacks its source roster")
    ids = [row.get("dataset_id") for row in rows]
    if any(type(value) is not int or value <= 0 for value in ids) or len(
        set(ids)
    ) != len(ids):
        raise ValueError("Public capture receipt identities are invalid or duplicated")
    return next((row for row in rows if row["dataset_id"] == identity), None)


def _check_restrictions(
    public: bytes, site: dict[str, Any], dataset: dict[str, Any]
) -> None:
    unit = site.get("collectionunit")
    if not isinstance(unit, dict):
        raise ValueError("Public source collection unit is missing")
    document = decode_neotoma_source(public)
    entries = document.get("data")
    if (
        not isinstance(entries, list)
        or len(entries) != 1
        or not isinstance(entries[0], dict)
    ):
        raise ValueError("Public source envelope is malformed")
    samples = dataset.get("samples")
    if not isinstance(samples, list) or any(
        not isinstance(row, dict) for row in samples
    ):
        raise ValueError("Public sample roster is malformed")
    outer_dataset = site.get("dataset")
    owners = [document, entries[0], site, unit, dataset, *samples]
    if isinstance(outer_dataset, dict):
        owners.append(outer_dataset)
    for owner in owners:
        for key, value in owner.items():
            if (
                key.casefold() in _RESTRICTION_FIELDS
                and value is not None
                and value is not False
            ):
                raise SourceUseRefusal(
                    "Public source has an explicit access restriction"
                )


def _source_fields(site: dict[str, Any], dataset: dict[str, Any]) -> dict[str, Any]:
    unit = site.get("collectionunit")
    if not isinstance(unit, dict):
        raise ValueError("Public source collection unit is missing")
    labels = site.get("geopolitical")
    if labels is None:
        labels = []
    if not isinstance(labels, list) or any(
        not isinstance(value, str) for value in labels
    ):
        raise ValueError("Public geopolitical labels are malformed")
    samples = dataset.get("samples")
    if not isinstance(samples, list) or any(
        not isinstance(row, dict) for row in samples
    ):
        raise ValueError("Public sample roster is malformed")
    ids = [positive_native_id(row.get("sampleid")) for row in samples]
    if len(ids) != len(set(ids)):
        raise ValueError("Public sample roster has duplicate identities")
    return {
        "site_id": positive_native_id(site.get("siteid")),
        "collection_unit_id": positive_native_id(unit.get("collectionunitid")),
        "dataset_id": positive_native_id(dataset.get("datasetid")),
        "sample_ids": ids,
        "source_geopolitical": labels,
    }


def assess_public_scopes(
    source_manifest: bytes,
    trusted_manifest_sha256: str,
    dataset_id: int,
    *,
    policy: bytes,
    capture_receipt: bytes,
    trusted_capture_sha256: str,
    load_public_response: Callable[[int], bytes],
    reviewer_records: Sequence[DecisionRecord] = (),
    verify_reviewer: DecisionVerifier | None = None,
    boundary: CountryBoundary | None = None,
) -> PublicScopes:
    """Evaluate an exact public edition without accessing unavailable datasets.

    The externally pinned HTTPS capture is acquisition evidence, not a network
    signature. Country access is a separate coordinate-class decision, restricted
    to a private derived country field; this function returns no raw coordinates
    Country is computed only when a separately validated boundary and metadata
    permission are both available. A result does not prove source equivalence.
    """
    frame = declare_source_frame(source_manifest, trusted_manifest_sha256)
    if boundary is not None and not isinstance(boundary, CountryBoundary):
        raise ValueError("Country boundary must be separately validated")
    if (
        type(dataset_id) is not int
        or dataset_id <= 0
        or sum(row.dataset_id == dataset_id for row in frame.occurrences) != 1
    ):
        raise ValueError("Dataset is outside the independently declared source frame")
    if not isinstance(policy, bytes) or sha256(policy).hexdigest() != _POLICY_SHA256:
        raise ValueError("Neotoma policy differs from its reviewed edition")
    if (
        not isinstance(capture_receipt, bytes)
        or not isinstance(trusted_capture_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", trusted_capture_sha256) is None
        or sha256(capture_receipt).hexdigest() != trusted_capture_sha256
    ):
        raise ValueError("Public capture differs from its trusted identity")
    capture = decode_neotoma_source(capture_receipt)
    if (
        capture.get("policy_sha256") != _POLICY_SHA256
        or capture.get("policy_url") != _POLICY_URL
    ):
        raise ValueError("Public capture policy differs")
    entry = _entry(capture, dataset_id)
    if (
        entry is None
        or entry.get("result") == "unresolved"
        or entry.get("status") in ("invalid", "unavailable")
    ):
        return PublicScopes(
            dataset_id, "unavailable", None, "unavailable", None, trusted_capture_sha256
        )
    if entry.get("result") is not None or entry.get("status") not in (
        None,
        "available",
    ):
        raise ValueError("Unknown public capture disposition")
    if (
        entry.get("url")
        != f"https://api.neotomadb.org/v2.0/data/downloads/{dataset_id}"
        or type(entry.get("http_status")) is not int
        or entry["http_status"] != 200
        or not isinstance(entry.get("response_sha256"), str)
        or re.fullmatch(r"[0-9a-f]{64}", entry["response_sha256"]) is None
    ):
        raise ValueError("Public response capture identity differs")
    require_reviewed_policy_time(entry.get("retrieved_utc"))
    public = load_public_response(dataset_id)
    if (
        not isinstance(public, bytes)
        or sha256(public).hexdigest() != entry["response_sha256"]
    ):
        raise ValueError("Public response differs from its capture")
    site, dataset = _dataset_response_with_site(public, dataset_id)
    dois = dataset.get("doi")
    if (
        dataset.get("database") != "European Pollen Database"
        or not isinstance(dois, list)
        or not dois
        or any(not isinstance(doi, str) or not doi.startswith("10.") for doi in dois)
    ):
        raise SourceUseRefusal("Current source database or DOI is unresolved")
    try:
        _check_restrictions(public, site, dataset)
    except SourceUseRefusal:
        return PublicScopes(
            dataset_id, "refused", None, "refused", None, trusted_capture_sha256
        )
    source = SourceIdentity(
        f"neotoma:dataset:{dataset_id}",
        trusted_capture_sha256,
        sha256(public).hexdigest(),
    )

    def assess(
        data_class: str,
        purpose: str,
        compute: Callable[[Mapping[str, bytes]], dict[str, Any]],
    ) -> InternalResult:
        context = {
            "attribution": "required",
            "license": "CC-BY-4.0",
            "output": "private",
            "raw_coordinate_export": "forbidden",
            "field_scope": (
                "site-unit-dataset-sample-identities-and-source-geopolitical"
                if data_class == "metadata"
                else "source-geometry-for-boundary-derived-country-only"
            ),
        }
        if data_class == "coordinates" and boundary is not None:
            context["boundary_authority_id"] = boundary.authority_id
        requirements = [
            (data_class, "analysis"),
            (data_class, "internal"),
            (data_class, "derivative"),
            ("exports", "internal"),
        ]
        if data_class == "coordinates":
            requirements.append(("coordinates", "coordinate"))
        requested_series = {
            UseRequest(source, kind, use, purpose).series for kind, use in requirements
        }
        if any(
            record.state == "allow"
            and record.request.series in requested_series
            and any(
                dict(record.conditions).get(key) != value
                for key, value in context.items()
            )
            for record in reviewer_records
        ):
            raise SourceUseRefusal(
                "Authority does not bind the exact field and output scope"
            )
        conditions = tuple(sorted(context.items()))
        grants = tuple(
            PublishedLicenseGrant(
                f"neotoma-occurrence:{dataset_id}:{data_class}:{kind}:{use}",
                "Neotoma Paleoecology Database",
                _POLICY_URL,
                _POLICY_SHA256,
                trusted_capture_sha256,
                UseRequest(source, kind, use, purpose),
                conditions,
            )
            for kind, use in requirements
        )
        plan = MaterializationPlan((source,), (data_class,), purpose)
        extras = tuple(requirements[2:])
        result = materialize_internal(
            plan,
            tuple(reviewer_records),
            context=context,
            verify=verify_reviewer,
            license_grants=grants,
            verify_license=lambda grant: grant in grants,
            additional_requirements=extras,
            load_source=lambda _: public,
            compute=compute,
        )
        if any(
            any(
                dict(authority.conditions).get(key) != value
                for key, value in context.items()
            )
            for authority in result.authorities
        ):
            raise SourceUseRefusal(
                "Authority does not bind the exact field and output scope"
            )
        return result

    try:

        def metadata_fields(captured: Mapping[str, bytes]) -> dict[str, Any]:
            current_site, current_dataset = _dataset_response_with_site(
                captured[source.native_key], dataset_id
            )
            return {
                **_source_fields(current_site, current_dataset),
                "source_frame_sha256": frame.manifest_sha256,
            }

        metadata = assess("metadata", METADATA_PURPOSE, metadata_fields)
        metadata_status = "permitted"
    except SourceUseRefusal:
        metadata, metadata_status = None, "refused"
    try:

        def country_scope(captured: Mapping[str, bytes]) -> dict[str, Any]:
            current_site, _ = _dataset_response_with_site(
                captured[source.native_key], dataset_id
            )
            geometry = current_site.get("geography")
            result: dict[str, Any] = {
                "dataset_id": dataset_id,
                "source_frame_sha256": frame.manifest_sha256,
                "source_geography_sha256": sha256(
                    native_json_text(geometry).encode()
                ).hexdigest(),
                "scope": "private_country_derivation_only",
            }
            if boundary is not None and metadata_status == "permitted":
                result["boundary_country"] = boundary.project(current_site)
            return result

        country = assess(
            "coordinates",
            COUNTRY_PURPOSE,
            country_scope,
        )
        country_status = "permitted_for_private_derivation"
    except SourceUseRefusal:
        country, country_status = None, "refused"
    return PublicScopes(
        dataset_id,
        metadata_status,
        metadata,
        country_status,
        country,
        trusted_capture_sha256,
    )
