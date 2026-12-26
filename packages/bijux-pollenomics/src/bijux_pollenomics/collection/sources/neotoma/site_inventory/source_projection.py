from __future__ import annotations

from collections.abc import Iterable
import copy

from ..client import positive_native_id
from .owner_metadata import (
    reconcile_dataset_doi,
    reconcile_owner_field,
    validate_chronology_owners,
)


def require_download_chronology_populations(download_rows: Iterable[object]) -> None:
    """Refuse missing or malformed native chronology arrays for live publication.

    This conservative shape check does not interpret an empty array or a
    provider-supplied placeholder as a scientific chronology conclusion.
    """
    for row in download_rows:
        site = row.get("site") if isinstance(row, dict) else None
        if not isinstance(site, dict):
            raise ValueError("Neotoma chronology population is unavailable")
        unit = site.get("collectionunit")
        chronologies = unit.get("chronologies") if isinstance(unit, dict) else None
        if chronologies is None:
            chronologies = site.get("chronologies")
        if not isinstance(chronologies, list) or any(
            not isinstance(item, dict) for item in chronologies
        ):
            raise ValueError(
                "Neotoma chronology population is unavailable or malformed"
            )


def build_neotoma_site_row_from_download(
    download_row: object,
) -> dict[str, object] | None:
    """Project one full dataset download into the site structure used downstream."""
    if not isinstance(download_row, dict):
        return None
    site = download_row.get("site")
    if not isinstance(site, dict):
        return None
    try:
        positive_native_id(site.get("siteid"))
    except ValueError as error:
        raise ValueError("Neotoma download has invalid site identity") from error

    row = {
        key: copy.deepcopy(value)
        for key, value in site.items()
        if key not in {"dataset", "collectionunit", "chronologies", "defaultchronology"}
    }
    dataset = build_neotoma_dataset_from_download(site)
    collection_unit = build_neotoma_collection_unit_from_download(site, dataset)
    if dataset is not None and collection_unit is None:
        raise ValueError("Neotoma dataset lacks a collection unit")
    row["collectionunits"] = [collection_unit] if collection_unit is not None else []
    return row


def build_neotoma_collection_unit_from_download(
    site: dict[str, object],
    dataset: dict[str, object] | None,
) -> dict[str, object] | None:
    """Normalize one collection unit from the full dataset download response."""
    collection_unit = site.get("collectionunit")
    if not isinstance(collection_unit, dict):
        return None
    if dataset is not None:
        try:
            positive_native_id(collection_unit.get("collectionunitid"))
        except ValueError as error:
            raise ValueError(
                "Neotoma dataset has invalid collection unit identity"
            ) from error
    row = {
        "collectionunitid": copy.deepcopy(collection_unit.get("collectionunitid")),
        "collectionunit": copy.deepcopy(collection_unit.get("collectionunit")),
        "handle": copy.deepcopy(collection_unit.get("handle")),
        "collectionunittype": copy.deepcopy(collection_unit.get("collunittype")),
        "collectiondevice": copy.deepcopy(collection_unit.get("collectiondevice")),
        "depositionalenvironment": copy.deepcopy(
            collection_unit.get("depositionalenvironment")
        ),
        "location": copy.deepcopy(collection_unit.get("location")),
        "notes": copy.deepcopy(collection_unit.get("notes")),
        "waterdepth": copy.deepcopy(collection_unit.get("waterdepth")),
        "datasets": [dataset] if dataset is not None else [],
    }
    gps_location = collection_unit.get("gpslocation")
    if isinstance(gps_location, dict):
        row["gpslocation"] = copy.deepcopy(gps_location)
    return row


def build_neotoma_dataset_from_download(
    site: dict[str, object],
) -> dict[str, object] | None:
    """Normalize one dataset record from the full dataset download response."""
    collection_unit = site.get("collectionunit")
    has_nested_dataset = isinstance(collection_unit, dict) and isinstance(
        collection_unit.get("dataset"), dict
    )
    if has_nested_dataset:
        assert isinstance(collection_unit, dict)
        dataset = {
            key: copy.deepcopy(value)
            for key, value in collection_unit["dataset"].items()
        }
    elif isinstance(site.get("dataset"), dict):
        site_dataset = site.get("dataset")
        if not isinstance(site_dataset, dict):
            return None
        dataset = {key: copy.deepcopy(value) for key, value in site_dataset.items()}
    else:
        return None
    outer_dataset = site.get("dataset")
    if isinstance(outer_dataset, dict):
        outer_id, inner_id = outer_dataset.get("datasetid"), dataset.get("datasetid")
        if outer_id is not None and inner_id is not None:
            try:
                same_owner = positive_native_id(outer_id) == positive_native_id(
                    inner_id
                )
            except ValueError as error:
                raise ValueError("Neotoma dataset source owner is invalid") from error
            if not same_owner:
                raise ValueError("Neotoma dataset source owner differs")
        elif has_nested_dataset and any(
            value is not None for value in outer_dataset.values()
        ):
            raise ValueError("Neotoma dataset source owner is unavailable")
        reconcile_dataset_doi(dataset, outer_dataset, preserve_existing=True)
        if has_nested_dataset:
            for field in outer_dataset:
                # Samples belong to the selected dataset representation;
                # the outer record is a fallback, not a second population.
                if field in {"doi", "samples"}:
                    continue
                reconcile_owner_field(
                    dataset, outer_dataset, field, f"dataset {inner_id!r}"
                )
    else:
        reconcile_dataset_doi(dataset, {}, preserve_existing=True)
    chronology_owner = collection_unit if isinstance(collection_unit, dict) else site
    chronologies = chronology_owner.get("chronologies")
    default_chronology = chronology_owner.get("defaultchronology")
    if chronologies is None:
        chronologies = site.get("chronologies")
    if default_chronology is None:
        default_chronology = site.get("defaultchronology")
    validate_chronology_owners(chronologies)
    dataset["chronologies"] = copy.deepcopy(chronologies)
    dataset["defaultchronology"] = copy.deepcopy(default_chronology)
    return dataset
