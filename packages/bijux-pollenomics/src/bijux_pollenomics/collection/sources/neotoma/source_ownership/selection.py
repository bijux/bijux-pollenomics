"""Reconcile selected dataset owners without discarding conflicting downloads."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, Literal

from ..client import (
    neotoma_download_dataset_id,
    positive_native_id,
    validate_neotoma_selected_download,
)


@dataclass(frozen=True)
class InventoryOwner:
    dataset_id: int
    site_id: int
    collection_unit_id: int
    dataset_type: str
    database: str


def _owner(site: Mapping[str, object], dataset: Mapping[str, object]) -> InventoryOwner:
    try:
        dataset_id = positive_native_id(dataset.get("datasetid"))
        site_id = positive_native_id(site.get("siteid"))
        unit_id = positive_native_id(site.get("collectionunitid"))
    except ValueError as error:
        raise ValueError("Selected inventory lacks a valid native owner") from error
    dataset_type, database = dataset.get("datasettype"), dataset.get("database")
    if any(
        not isinstance(value, str) or not value.strip()
        for value in (dataset_type, database)
    ):
        raise ValueError("Selected inventory source type or database is unavailable")
    assert isinstance(dataset_type, str) and isinstance(database, str)
    if dataset_type != "pollen":
        raise ValueError("Selected inventory is not a pollen dataset")
    return InventoryOwner(dataset_id, site_id, unit_id, dataset_type, database)


def reconcile_selected_downloads(
    inventory_rows: Sequence[Mapping[str, object]],
    downloads: Sequence[Mapping[str, object]],
) -> list[dict[str, Any]]:
    """Account for every selected dataset and download without inferring ownership.

    Row indexes refer to the supplied source populations. A quarantined download
    remains in its original source collection; this function never mutates it.
    """
    selected: dict[int, list[tuple[int, InventoryOwner | None]]] = defaultdict(list)
    unresolved: list[dict[str, Any]] = []
    for index, row in enumerate(inventory_rows):
        site = row.get("site")
        datasets = site.get("datasets") if isinstance(site, Mapping) else None
        if not isinstance(datasets, list) or not datasets:
            unresolved.append(
                {
                    "inventory_row": index,
                    "status": "unresolved_inventory",
                    "reason": "datasets_unavailable",
                }
            )
            continue
        assert isinstance(site, Mapping)
        for dataset in datasets:
            if not isinstance(dataset, Mapping):
                unresolved.append(
                    {
                        "inventory_row": index,
                        "status": "unresolved_inventory",
                        "reason": "dataset_unavailable",
                    }
                )
                continue
            try:
                dataset_id = positive_native_id(dataset.get("datasetid"))
            except ValueError:
                unresolved.append(
                    {
                        "inventory_row": index,
                        "status": "unresolved_inventory",
                        "reason": "dataset_identity_unavailable",
                    }
                )
                continue
            try:
                owner = _owner(site, dataset)
            except ValueError:
                owner = None
            selected[dataset_id].append((index, owner))

    returned: dict[int, list[tuple[int, Mapping[str, object]]]] = defaultdict(list)
    for index, row in enumerate(downloads):
        identity = neotoma_download_dataset_id(dict(row), clean_optional_text_fn=str)
        if identity is None:
            unresolved.append(
                {
                    "download_row": index,
                    "status": "quarantined_download",
                    "reason": "dataset_identity_unavailable",
                }
            )
        else:
            returned[identity].append((index, row))

    outcomes = []
    for dataset_id in sorted(selected.keys() | returned.keys()):
        inventory = selected.get(dataset_id, [])
        available = returned.get(dataset_id, [])
        status: Literal["accepted", "quarantined"] = "quarantined"
        reason = ""
        if len(inventory) != 1:
            reason = "selected_owner_missing_or_ambiguous"
        elif inventory[0][1] is None:
            reason = "selected_owner_incomplete"
        elif len(available) != 1:
            reason = "download_missing_or_ambiguous"
        else:
            owner = inventory[0][1]
            assert owner is not None
            try:
                validate_neotoma_selected_download(
                    dict(available[0][1]),
                    expected_dataset_id=owner.dataset_id,
                    expected_site_id=owner.site_id,
                    expected_collection_unit_id=owner.collection_unit_id,
                    expected_dataset_type=owner.dataset_type,
                    expected_database=owner.database,
                    allow_outer_only=True,
                    allow_nested_only=True,
                )
            except ValueError as error:
                reason = str(error)
            else:
                status = "accepted"
                site = available[0][1]["site"]
                assert isinstance(site, Mapping)
                unit = site["collectionunit"]
                assert isinstance(unit, Mapping)
                reason = (
                    "selected_owner_matches_legacy_outer_only"
                    if "dataset" not in unit
                    else "selected_owner_matches_legacy_nested_only"
                    if "dataset" not in site
                    else "selected_owner_matches"
                )
        outcomes.append(
            {
                "dataset_id": dataset_id,
                "expected_owner": (
                    asdict(inventory[0][1])
                    if len(inventory) == 1 and inventory[0][1] is not None
                    else None
                ),
                "inventory_rows": [i for i, _ in inventory],
                "download_rows": [i for i, _ in available],
                "status": status,
                "reason": reason,
            }
        )
    return outcomes + unresolved
