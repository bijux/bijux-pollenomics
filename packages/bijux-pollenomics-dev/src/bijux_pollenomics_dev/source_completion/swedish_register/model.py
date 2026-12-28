"""Reconcile Swedish source membership without inferring physical-site identity."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SwedishSourceRegister:
    """Source-keyed rows; a screen result does not establish reconstruction readiness."""

    sites: tuple[dict[str, Any], ...]
    units: tuple[dict[str, Any], ...]
    datasets: tuple[dict[str, Any], ...]
    samples: tuple[dict[str, Any], ...]


OWNER_DISPOSITIONS = frozenset(
    {
        "accepted",
        "quarantined",
        "quarantined_download",
        "unresolved_inventory",
        "unverified",
    }
)


def current_admission(disposition: str) -> str:
    """Keep current source-owner refusal separate from historic screen decisions."""
    if disposition not in OWNER_DISPOSITIONS:
        raise ValueError("Source owner disposition is invalid")
    if disposition in {"quarantined", "quarantined_download"}:
        return "refused_source_owner"
    if disposition == "accepted":
        return "requires_reassessment"
    return "unresolved_source_owner"


def register_records(register: SwedishSourceRegister) -> list[dict[str, Any]]:
    """Represent every retained entity, including owners with no sampled children.

    The entity kind identifies the primary key; nullable child keys never imply
    a missing parent. Query membership and country status are site attributes,
    repeated for every child to make grouped support counts unambiguous.
    """
    sites = {row["site_id"]: row for row in register.sites}
    records = []
    for kind, rows in (
        ("site", register.sites),
        ("collection_unit", register.units),
        ("dataset", register.datasets),
        ("sample", register.samples),
    ):
        for row in rows:
            site = sites[row["site_id"]]
            records.append(
                {
                    "entity_kind": kind,
                    "source_partition": "neotoma",
                    "site_id": row["site_id"],
                    "source_site_id": site["source_site_id"],
                    "collection_unit_id": row.get("collection_unit_id"),
                    "dataset_id": row.get("dataset_id"),
                    "sample_id": row.get("sample_id"),
                    "country_code": site["country_code"],
                    "query_member": site["query_member"],
                    "source_label_sweden": site["source_label_sweden"],
                    "physical_group_id": None,
                    "physical_group_status": "unresolved",
                    "source_owner_disposition": row.get("source_owner_disposition"),
                    "current_lra_admission_status": current_admission(
                        row["source_owner_disposition"]
                    )
                    if kind == "sample"
                    else None,
                    "source_name": site["source_name"],
                    "source_geopolitical": site["source_geopolitical"],
                    "country_decision_method": site["country_decision_method"],
                    "country_decision_status": site["country_decision_status"],
                    "country_ambiguity_reason": site["country_ambiguity_reason"],
                    "boundary_version": site["boundary_version"],
                    "screen_status": row.get("screen_status"),
                    "lra_admission_status": row.get("lra_admission_status"),
                    "reason_codes": row.get("reason_codes"),
                    "owned_comparable_age_claim_ids": row.get(
                        "owned_comparable_age_claim_ids"
                    ),
                }
            )
    return records


def _index(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    result = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not value or value in result:
            raise ValueError(f"Missing or duplicate {key}")
        result[value] = row
    return result


def _references(row: dict[str, Any], field: str, owners: dict[str, Any]) -> bool:
    value = row.get(field)
    return isinstance(value, str) and value in owners


def _source_label_sweden(site: Mapping[str, Any]) -> bool:
    """Recognize literal Swedish country labels in the supported source grammar."""
    labels = site.get("source_geopolitical")
    if labels is None:
        return False
    if not isinstance(labels, list) or any(
        not isinstance(value, str) for value in labels
    ):
        raise ValueError("Unsupported source geopolitical label representation")
    return any(value.strip().casefold() == "sweden" for value in labels)


@dataclass(frozen=True)
class _SourceOwners:
    """Selected native hierarchy before any scientific screening."""

    sites: dict[str, dict[str, Any]]
    units: dict[str, dict[str, Any]]
    datasets: dict[str, dict[str, Any]]
    samples: dict[str, dict[str, Any]]


def _select_source_owners(
    sites: list[dict[str, Any]],
    units: list[dict[str, Any]],
    datasets: list[dict[str, Any]],
    samples: list[dict[str, Any]],
    query_site_ids: set[int],
) -> _SourceOwners:
    """Select and validate the source hierarchy independently of screen status."""
    if any(type(value) is not int or value <= 0 for value in query_site_ids):
        raise ValueError("Invalid native query site identity")
    site_index = _index(sites, "site_id")
    native_sites = {}
    for key, site in site_index.items():
        native = site.get("source_site_id")
        if type(native) is not int or native <= 0 or native in native_sites:
            raise ValueError("Missing or duplicate native site identity")
        native_sites[native] = key
    if not query_site_ids <= native_sites.keys():
        raise ValueError("Query membership is absent from retained site snapshot")
    selected = {
        key: row
        for key, row in site_index.items()
        if row.get("country_code") == "SE"
        or _source_label_sweden(row)
        or row["source_site_id"] in query_site_ids
    }
    unit_index = _index(units, "collection_unit_id")
    dataset_index = _index(datasets, "dataset_id")
    sample_index = _index(samples, "sample_id")
    selected_units = {
        key: row for key, row in unit_index.items() if row.get("site_id") in selected
    }
    selected_datasets = {
        key: row
        for key, row in dataset_index.items()
        if _references(row, "site_id", selected)
        or _references(row, "collection_unit_id", selected_units)
    }
    selected_samples = {
        key: row
        for key, row in sample_index.items()
        if _references(row, "site_id", selected)
        or _references(row, "collection_unit_id", selected_units)
        or _references(row, "dataset_id", selected_datasets)
    }
    for row in selected_units.values():
        if row.get("country_code") != selected[row["site_id"]].get("country_code"):
            raise ValueError("Collection unit country differs from its site")
    for row in selected_datasets.values():
        unit_id = row.get("collection_unit_id")
        unit = selected_units.get(unit_id) if isinstance(unit_id, str) else None
        if unit is None or any(
            row.get(k) != unit.get(k) for k in ("site_id", "country_code")
        ):
            raise ValueError("Dataset owner differs from its collection unit")
    for row in selected_samples.values():
        dataset_id = row.get("dataset_id")
        dataset = (
            selected_datasets.get(dataset_id) if isinstance(dataset_id, str) else None
        )
        if (
            not isinstance(dataset_id, str)
            or dataset is None
            or any(
                row.get(k) != dataset.get(k)
                for k in ("site_id", "collection_unit_id", "country_code")
            )
        ):
            raise ValueError("Sample owner differs from its dataset")
    return _SourceOwners(selected, selected_units, selected_datasets, selected_samples)


def select_source_occurrences(
    sites: list[dict[str, Any]],
    units: list[dict[str, Any]],
    datasets: list[dict[str, Any]],
    samples: list[dict[str, Any]],
    query_site_ids: set[int],
) -> list[dict[str, Any]]:
    """Emit selected identity-only rows, without scientific or screen admission.

    This shares the full register's owner selection, but is not a screened
    register, a model input, or evidence that any sample has an accepted age.
    Source-use qualification must happen before supplying source fields here.
    """
    owners = _select_source_owners(sites, units, datasets, samples, query_site_ids)
    result = []
    for kind, rows in (
        ("site", owners.sites),
        ("collection_unit", owners.units),
        ("dataset", owners.datasets),
        ("sample", owners.samples),
    ):
        for key in sorted(rows):
            row = rows[key]
            site = owners.sites[row["site_id"]]
            result.append(
                {
                    "entity_kind": kind,
                    "site_id": row["site_id"],
                    "collection_unit_id": row.get("collection_unit_id"),
                    "dataset_id": row.get("dataset_id"),
                    "sample_id": row.get("sample_id"),
                    "source_site_id": site["source_site_id"],
                    "country_code": site["country_code"],
                    "query_member": site["source_site_id"] in query_site_ids,
                    "source_label_sweden": _source_label_sweden(site),
                    "scientific_screen_status": "not_assessed",
                }
            )
    return result


def reconcile_register(
    sites: list[dict[str, Any]],
    units: list[dict[str, Any]],
    datasets: list[dict[str, Any]],
    samples: list[dict[str, Any]],
    screen: list[dict[str, Any]],
    query_site_ids: set[int],
    *,
    owner_statuses: Mapping[str, str] | None = None,
) -> SwedishSourceRegister:
    """Join the frozen query/assigned union, refusing missing or changed owners.

    Query membership is a source claim, not a country or physical-basin decision.
    Unit and dataset rows are retained even when no sample belongs to them.
    """
    owners = _select_source_owners(sites, units, datasets, samples, query_site_ids)
    selected, selected_units = owners.sites, owners.units
    selected_datasets, selected_samples = owners.datasets, owners.samples
    screen_index = _index(screen, "sample_id")
    output_samples = []
    for row in selected_samples.values():
        dataset_id = row.get("dataset_id")
        dataset = (
            selected_datasets.get(dataset_id) if isinstance(dataset_id, str) else None
        )
        decision = screen_index.get(row["sample_id"])
        if (
            not isinstance(dataset_id, str)
            or dataset is None
            or any(
                row.get(k) != dataset.get(k)
                for k in ("site_id", "collection_unit_id", "country_code")
            )
        ):
            raise ValueError("Sample owner differs from its dataset")
        if decision is None or any(
            row.get(k) != decision.get(k)
            for k in ("site_id", "collection_unit_id", "dataset_id", "country_code")
        ):
            raise ValueError("Sample owner differs from its screen")
        output_samples.append(
            {
                key: row[key]
                for key in ("site_id", "collection_unit_id", "dataset_id", "sample_id")
            }
            | {
                key: decision[key]
                for key in (
                    "screen_status",
                    "lra_admission_status",
                    "reason_codes",
                    "owned_comparable_age_claim_ids",
                )
            }
            | {
                "source_owner_disposition": (owner_statuses or {}).get(
                    dataset_id, "unverified"
                )
            }
        )
    if {
        key
        for key, row in screen_index.items()
        if _references(row, "site_id", selected)
        or _references(row, "collection_unit_id", selected_units)
        or _references(row, "dataset_id", selected_datasets)
        or key in selected_samples
    } != selected_samples.keys():
        raise ValueError("Sample membership differs from its screen")
    return SwedishSourceRegister(
        sites=tuple(
            {
                "site_id": key,
                "source_site_id": row["source_site_id"],
                "country_code": row["country_code"],
                "query_member": row["source_site_id"] in query_site_ids,
                "source_label_sweden": _source_label_sweden(row),
                "source_name": row.get("source_payload", {}).get("sitename"),
                "source_geopolitical": row.get("source_geopolitical"),
                "country_decision_method": row.get("country_decision_method"),
                "country_decision_status": row.get("country_decision_status"),
                "country_ambiguity_reason": row.get("country_ambiguity_reason"),
                "boundary_version": row.get("boundary_version"),
            }
            for key, row in sorted(selected.items())
        ),
        units=tuple(
            {key: row[key] for key in ("site_id", "collection_unit_id")}
            for _, row in sorted(selected_units.items())
        ),
        datasets=tuple(
            {key: row[key] for key in ("site_id", "collection_unit_id", "dataset_id")}
            | {
                "source_owner_disposition": (owner_statuses or {}).get(
                    row["dataset_id"], "unverified"
                )
            }
            for _, row in sorted(selected_datasets.items())
        ),
        samples=tuple(sorted(output_samples, key=lambda row: row["sample_id"])),
    )
