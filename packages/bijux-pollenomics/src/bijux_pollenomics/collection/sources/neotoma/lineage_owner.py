"""Derive safe compact-lineage scope from verified selected source owners."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from bijux_pollenomics.core.filesystem import read_regular_file

from bijux_pollenomics.analysis.lra.materialization.reading import read_neotoma_evidence

from .client import decode_neotoma_json_object, positive_native_id
from .roundtrip import audit_neotoma_roundtrip


@dataclass(frozen=True)
class LineageOwnerScope:
    """Bound locators to accepted dataset owners and unambiguous shared units."""

    accepted_datasets: frozenset[str]
    accepted_sites: frozenset[str]
    quarantined_sites: frozenset[str]
    mixed_sites: frozenset[str]
    unmaterialized_quarantined_sites: frozenset[str]
    safe_units: frozenset[str]
    evidence_status: str
    source_snapshot_id: str
    owner_files: tuple[tuple[str, str], ...]
    selected_datasets: int
    unmaterialized_datasets: int

    def allows(self, surface: str, row: Mapping[str, object]) -> bool:
        if surface == "sites":
            return True
        if surface in {"datasets", "samples", "age_claims", "observations"}:
            return row.get("dataset_id") in self.accepted_datasets
        return row.get("collection_unit_id") in self.safe_units


def lineage_owner_scope(raw_root: Path, relational_root: Path) -> LineageOwnerScope:
    """Verify raw/relational correspondence before exposing accepted-owner locators."""
    evidence = read_neotoma_evidence(raw_root, relational_root)
    if not evidence.owner_files or evidence.unresolved_inventory_occurrences:
        raise ValueError("Selected source ownership is unavailable or unresolved")
    audit = audit_neotoma_roundtrip(raw_root, relational_root)
    reconciliation = audit.get("reconciliation")
    if (
        not isinstance(reconciliation, Mapping)
        or reconciliation.get("match") is not True
    ):
        raise ValueError("Native source and relational occurrences differ")
    statuses = dict(evidence.selected_owner_statuses)
    accepted = {
        identity for identity, status in statuses.items() if status == "accepted"
    }
    sites: dict[str, set[str]] = defaultdict(set)
    units: dict[str, set[str]] = defaultdict(set)
    materialized: set[str] = set()
    materialized_sites: set[str] = set()
    for source in evidence.rows("datasets"):
        row = source.payload()
        dataset, site, unit = (
            row.get("dataset_id"),
            row.get("site_id"),
            row.get("collection_unit_id"),
        )
        if not all(isinstance(value, str) and value for value in (dataset, site, unit)):
            raise ValueError("Relational dataset ownership is incomplete")
        assert (
            isinstance(dataset, str) and isinstance(site, str) and isinstance(unit, str)
        )
        materialized.add(dataset)
        materialized_sites.add(site)
        disposition = "accepted" if dataset in accepted else "quarantined"
        sites[site].add(disposition)
        units[unit].add(disposition)
    if accepted - materialized:
        raise ValueError("An accepted source dataset is not materialized")
    inventory_name = "neotoma_pollen_dataset_inventory.json"
    inventory_bytes = read_regular_file(
        raw_root.parent / inventory_name, max_bytes=32 * 1024 * 1024
    )
    if sha256(inventory_bytes).hexdigest() != dict(evidence.owner_files).get(
        inventory_name
    ):
        raise ValueError("Selected source inventory changed")
    inventory = decode_neotoma_json_object(inventory_bytes)
    retained = inventory.get("retained_rows")
    if not isinstance(retained, list):
        raise ValueError("Selected source inventory is unavailable")
    for record in retained:
        if not isinstance(record, Mapping) or not isinstance(
            record.get("site"), Mapping
        ):
            raise ValueError("Selected source owner location is unavailable")
        site = record["site"]
        assert isinstance(site, Mapping)
        try:
            site_id = f"neotoma:site:{positive_native_id(site.get('siteid'))}"
            unit_id = f"neotoma:collection-unit:{positive_native_id(site.get('collectionunitid'))}"
        except ValueError as error:
            raise ValueError("Selected source owner location is unavailable") from error
        datasets = site.get("datasets")
        if not isinstance(datasets, list):
            raise ValueError("Selected source owner inventory is unavailable")
        for dataset in datasets:
            if not isinstance(dataset, Mapping):
                raise ValueError("Selected source dataset identity is unavailable")
            identity = f"neotoma:dataset:{positive_native_id(dataset.get('datasetid'))}"
            disposition = "accepted" if identity in accepted else "quarantined"
            sites[site_id].add(disposition)
            units[unit_id].add(disposition)
    evidence.assert_unchanged()
    return LineageOwnerScope(
        accepted_datasets=frozenset(accepted),
        accepted_sites=frozenset(
            site for site, states in sites.items() if "accepted" in states
        ),
        quarantined_sites=frozenset(
            site for site, states in sites.items() if states == {"quarantined"}
        ),
        mixed_sites=frozenset(
            site
            for site, states in sites.items()
            if states == {"accepted", "quarantined"}
        ),
        unmaterialized_quarantined_sites=frozenset(
            site
            for site, states in sites.items()
            if states == {"quarantined"} and site not in materialized_sites
        ),
        safe_units=frozenset(
            unit for unit, states in units.items() if states == {"accepted"}
        ),
        evidence_status=evidence.owner_evidence_status,
        source_snapshot_id=str(evidence.manifest()["source_snapshot_id"]),
        owner_files=evidence.owner_files,
        selected_datasets=len(statuses),
        unmaterialized_datasets=len(set(statuses) - materialized),
    )
