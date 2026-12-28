"""Project already-authorized native metadata into source-owner surfaces."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
from bijux_pollenomics.evidence.source_use.materialization import InternalResult

from .public_scopes import COUNTRY_PURPOSE, METADATA_PURPOSE, PublicScopes
from .query_scope import QUERY_PURPOSE
from .source_frame import declare_source_frame


@dataclass(frozen=True)
class AuthorizedFrame:
    """Internal metadata projection; unavailable child support remains unknown."""

    surfaces: dict[str, list[dict[str, Any]]]
    withheld: tuple[dict[str, Any], ...]
    query_occurrences: tuple[dict[str, Any], ...]
    query_site_ids: frozenset[int]
    unresolved_query_site_ids: frozenset[int]


def _qualified(
    result: InternalResult, purpose: str, data_class: str, identity: int
) -> None:
    if (
        not isinstance(result, InternalResult)
        or result.plan.purpose != purpose
        or result.plan.data_classes != (data_class,)
        or len(result.plan.sources) != 1
        or result.plan.sources[0].native_key != f"neotoma:dataset:{identity}"
    ):
        raise ValueError("Authorized source scope or owner differs")


def _project_authorized_frame(
    manifest: bytes,
    trusted_manifest_sha256: str,
    scopes: tuple[PublicScopes, ...],
    query: InternalResult,
) -> AuthorizedFrame:
    """Project trusted in-process scope results; this is not an authority boundary.

    A publisher must obtain these results directly from the maintained scope
    owners and retain their input evidence. This helper cannot authenticate a
    caller-assembled permission claim, and it never opens a withheld payload.
    """
    frame = declare_source_frame(manifest, trusted_manifest_sha256)
    if (
        not isinstance(scopes, tuple)
        or any(not isinstance(item, PublicScopes) for item in scopes)
        or len({item.dataset_id for item in scopes}) != len(scopes)
        or {item.dataset_id for item in scopes}
        != {item.dataset_id for item in frame.occurrences}
    ):
        raise ValueError("Source scope dispositions do not cover the declared frame")
    if (
        not isinstance(query, InternalResult)
        or query.plan.purpose != QUERY_PURPOSE
        or query.plan.data_classes != ("metadata",)
        or len(query.plan.sources) != 1
        or query.plan.sources[0].native_key != "neotoma:query:sweden-pollen:gpid:5392"
    ):
        raise ValueError("Query membership lacks its authorized source scope")
    query_value = query.value
    if not isinstance(query_value, dict):
        raise ValueError("Authorized query projection is malformed")
    query_rows = query_value.get("occurrences")
    if not isinstance(query_rows, list):
        raise ValueError("Authorized query occurrence roster is absent")
    query_ids: set[int] = set()
    for index, row in enumerate(query_rows):
        if (
            not isinstance(row, dict)
            or type(row.get("source_index")) is not int
            or row["source_index"] != index
        ):
            raise ValueError("Authorized query occurrences are missing or reordered")
        query_ids.add(positive_native_id(row.get("source_site_id")))

    sites: dict[str, dict[str, Any]] = {}
    units: dict[str, dict[str, Any]] = {}
    datasets: dict[str, dict[str, Any]] = {}
    samples: dict[str, dict[str, Any]] = {}
    withheld = []

    def insert_unique(
        target: dict[str, dict[str, Any]], key: str, value: dict[str, Any]
    ) -> None:
        existing = target.get(key)
        if existing is not None and existing != value:
            raise ValueError("Native source owner or country evidence conflicts")
        target[key] = value

    for scope in scopes:
        if scope.metadata_status not in {
            "permitted",
            "refused",
            "unavailable",
        } or scope.country_status not in {
            "permitted_for_private_derivation",
            "refused",
            "unavailable",
        }:
            raise ValueError("Unknown source-use disposition")
        if (scope.metadata_status == "permitted") != (scope.metadata is not None):
            raise ValueError("Metadata disposition differs from its authority")
        if (scope.country_status == "permitted_for_private_derivation") != (
            scope.country is not None
        ):
            raise ValueError("Country disposition differs from its authority")
        if scope.metadata is None:
            withheld.append(
                {
                    "dataset_id": scope.dataset_id,
                    "metadata_status": scope.metadata_status,
                    "country_status": scope.country_status,
                    "owner": None,
                    "country": None,
                    "sample_support": "unknown",
                }
            )
            continue
        _qualified(scope.metadata, METADATA_PURPOSE, "metadata", scope.dataset_id)
        metadata = scope.metadata.value
        if not isinstance(metadata, dict):
            raise ValueError("Authorized metadata projection is malformed")
        if (
            metadata.get("source_frame_sha256") != frame.manifest_sha256
            or metadata.get("dataset_id") != scope.dataset_id
        ):
            raise ValueError("Metadata differs from its declared source frame")
        site_number = positive_native_id(metadata.get("site_id"))
        unit_number = positive_native_id(metadata.get("collection_unit_id"))
        sample_ids = metadata.get("sample_ids")
        labels = metadata.get("source_geopolitical")
        if (
            not isinstance(sample_ids, list)
            or not isinstance(labels, list)
            or any(not isinstance(label, str) for label in labels)
        ):
            raise ValueError("Authorized metadata fields are malformed")
        native_samples = [positive_native_id(value) for value in sample_ids]
        if len(native_samples) != len(set(native_samples)):
            raise ValueError("Authorized sample identities are duplicated")
        country_code = "UNASSIGNED"
        country_state = "country_authority_unavailable"
        country_details: dict[str, Any] = {}
        if scope.country is not None:
            _qualified(scope.country, COUNTRY_PURPOSE, "coordinates", scope.dataset_id)
            if scope.country.plan.sources != scope.metadata.plan.sources:
                raise ValueError("Country and metadata source editions differ")
            country_value = scope.country.value
            if not isinstance(country_value, dict):
                raise ValueError("Authorized country projection is malformed")
            if (
                country_value.get("source_frame_sha256") != frame.manifest_sha256
                or country_value.get("dataset_id") != scope.dataset_id
            ):
                raise ValueError("Country scope differs from its declared source frame")
            boundary = country_value.get("boundary_country")
            if isinstance(boundary, dict):
                projected_code = boundary.get("final_country_code")
                if not isinstance(projected_code, str) or projected_code not in {
                    "SE",
                    "DK",
                    "NO",
                    "FI",
                    "UNASSIGNED",
                }:
                    raise ValueError(
                        "Country projection uses an unsupported disposition"
                    )
                country_code = projected_code
                projected_state = boundary.get("decision_status")
                if not isinstance(projected_state, str) or projected_state not in {
                    "assigned",
                    "review",
                    "unassigned",
                    "refused",
                }:
                    raise ValueError(
                        "Country projection has an unknown decision status"
                    )
                country_state = projected_state
                if country_code != "UNASSIGNED" and (
                    country_state != "assigned"
                    or boundary.get("decision_method") != "strict_boundary_containment"
                    or boundary.get("source_vs_derived_comparison") == "conflicts"
                ):
                    raise ValueError("Country assignment lacks its source decision")
                authority_id = boundary.get("boundary_authority_id")
                if not isinstance(authority_id, str) or any(
                    dict(record.conditions).get("boundary_authority_id") != authority_id
                    for record in scope.country.authorities
                ):
                    raise ValueError(
                        "Country projection lacks its bound boundary authority"
                    )
                country_details = boundary
            else:
                country_state = "boundary_not_assessed"
        site_id = f"neotoma:site:{site_number}"
        unit_id = f"neotoma:collection-unit:{unit_number}"
        dataset_id = f"neotoma:dataset:{scope.dataset_id}"
        site = {
            "site_id": site_id,
            "source_site_id": site_number,
            "country_code": country_code,
            "source_geopolitical": labels,
            "country_decision_status": country_state,
            "country_decision_method": country_details.get("decision_method"),
            "country_ambiguity_reason": country_details.get("ambiguity_reason"),
            "country_refusal_reason": country_details.get("refusal_reason"),
            "boundary_artifact_digest": country_details.get("boundary_artifact_digest"),
            "boundary_authority_id": country_details.get("boundary_authority_id"),
            "source_vs_derived_comparison": country_details.get(
                "source_vs_derived_comparison"
            ),
            "boundary_version": country_details.get("boundary_version"),
        }
        prior_site = sites.get(site_id)
        if prior_site is None or prior_site == site:
            sites[site_id] = site
        else:
            if any(
                prior_site.get(key) != site.get(key)
                for key in ("site_id", "source_site_id", "source_geopolitical")
            ):
                raise ValueError("Native source site identity or labels conflict")
            sites[site_id] = {
                **site,
                "country_code": "UNASSIGNED",
                "country_decision_status": "mixed_country_evidence",
                "country_decision_method": None,
                "country_ambiguity_reason": None,
                "country_refusal_reason": None,
                "boundary_artifact_digest": None,
                "boundary_authority_id": None,
                "source_vs_derived_comparison": None,
                "boundary_version": None,
            }
        insert_unique(
            units,
            unit_id,
            {
                "site_id": site_id,
                "collection_unit_id": unit_id,
                "country_code": "UNASSIGNED",
            },
        )
        if dataset_id in datasets:
            raise ValueError("Duplicate authorized dataset identity")
        datasets[dataset_id] = {
            "site_id": site_id,
            "collection_unit_id": unit_id,
            "dataset_id": dataset_id,
            "country_code": country_code,
        }
        for sample_number in native_samples:
            sample_id = f"neotoma:sample:{sample_number}"
            if sample_id in samples:
                raise ValueError("Sample identity occurs under multiple datasets")
            samples[sample_id] = {
                "site_id": site_id,
                "collection_unit_id": unit_id,
                "dataset_id": dataset_id,
                "sample_id": sample_id,
                "country_code": country_code,
            }
    # Each child retains its own identity; shared site classification is
    # deliberately unresolved when its source editions disagree on country use.
    for table in (units, datasets, samples):
        for row in table.values():
            row["country_code"] = sites[row["site_id"]]["country_code"]
    available_sites = {int(row["source_site_id"]) for row in sites.values()}
    return AuthorizedFrame(
        {
            "site": list(sites.values()),
            "collection_unit": list(units.values()),
            "dataset": list(datasets.values()),
            "sample": list(samples.values()),
        },
        tuple(withheld),
        tuple(query_rows),
        frozenset(query_ids & available_sites),
        frozenset(query_ids - available_sites),
    )
