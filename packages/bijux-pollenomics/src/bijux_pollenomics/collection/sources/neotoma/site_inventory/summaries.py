from __future__ import annotations

import math

from bijux_pollenomics.core.text import clean_optional_text

from ..chronology import AgeRangeAggregate, merge_age_ranges
from ..client import positive_native_id
from .merging import (
    dataset_key,
    normalize_chronologies,
    normalize_collection_units,
    normalize_datasets,
    sort_datasets,
)

COUNT_AVAILABILITY_SCHEMA = "neotoma-site-count-availability.v1"


def validate_neotoma_count_availability(row: dict[str, object]) -> None:
    """Refuse unknown or unversioned explicit count unavailability."""
    for field in ("dataset_count", "sample_count", "chronology_count", "taxon_count"):
        value = row.get(field)
        if isinstance(value, float) and (
            not math.isfinite(value) or not value.is_integer()
        ):
            raise ValueError(f"Neotoma {field} must be an exact integer count")
    keys = ("sample_count", "analysis_unit_count", "taxon_count")
    if (
        "count_availability_schema" in row
        and row["count_availability_schema"] != COUNT_AVAILABILITY_SCHEMA
    ):
        raise ValueError("Unknown Neotoma count availability schema")
    if "count_availability_schema" not in row and any(
        key in row and row[key] is None for key in keys
    ):
        raise ValueError("Unversioned Neotoma count availability")
    if "count_availability_schema" in row:
        if any(key not in row or not _valid_available_count(row[key]) for key in keys):
            raise ValueError("Invalid Neotoma count availability values")
        if all(row[key] is not None for key in keys):
            raise ValueError(
                "Neotoma count availability marker has no unavailable count"
            )


def _valid_available_count(value: object) -> bool:
    return value is None or (type(value) is int and value >= 0)


def _native_identity(value: object) -> str:
    try:
        return str(positive_native_id(value))
    except ValueError:
        return ""


def _native_taxon_key(item: dict[str, object]) -> tuple[str, str] | None:
    raw_id = item.get("taxonid")
    taxon_id = _native_identity(raw_id) if raw_id is not None else ""
    raw_name = item.get("variablename")
    if (raw_id is not None and not taxon_id) or (
        raw_name is not None and not isinstance(raw_name, str)
    ):
        return None
    name = clean_optional_text(raw_name)
    return (taxon_id, name) if taxon_id or name else None


def populate_neotoma_site_summary_fields(row: dict[str, object]) -> None:
    """Populate denormalized summary fields used by raw artifacts and map popups."""
    collection_units = normalize_collection_units(row.get("collectionunits"))
    datasets = [
        dataset
        for unit in collection_units
        for dataset in normalize_datasets(unit.get("datasets"))
    ]
    row["collectionunits"] = collection_units
    row["dataset_count"] = len({dataset_key(dataset) for dataset in datasets})
    row["dataset_ids"] = [
        clean_optional_text(dataset.get("datasetid"))
        for dataset in sort_datasets(datasets)
        if clean_optional_text(dataset.get("datasetid"))
    ]
    row["dataset_types"] = sorted(
        {
            clean_optional_text(dataset.get("datasettype"))
            for dataset in datasets
            if clean_optional_text(dataset.get("datasettype"))
        }
    )
    row["databases"] = sorted(
        {
            clean_optional_text(dataset.get("database"))
            for dataset in datasets
            if clean_optional_text(dataset.get("database"))
        }
    )

    sample_ids: set[str] = set()
    analysis_unit_ids: set[str] = set()
    chronology_ids: set[str] = set()
    taxon_keys: set[tuple[str, str]] = set()
    age_ranges_by_units: dict[str, AgeRangeAggregate] = {}
    samples_available = True
    analysis_units_available = True
    taxa_available = True
    chronologies_available = True

    for dataset in datasets:
        if count_neotoma_dataset_chronologies(dataset) is None:
            chronologies_available = False
        for chronology in normalize_chronologies(dataset.get("chronologies")):
            chronology_id = chronology_key(chronology)
            if chronology_id:
                chronology_ids.add(chronology_id)

        merge_age_ranges(age_ranges_by_units, dataset.get("agerange"))

        samples = dataset.get("samples")
        if not isinstance(samples, list):
            samples_available = False
            analysis_units_available = False
            taxa_available = False
            continue
        for sample in samples:
            if not isinstance(sample, dict):
                samples_available = False
                analysis_units_available = False
                taxa_available = False
                continue
            sample_id = _native_identity(sample.get("sampleid"))
            if sample_id:
                sample_ids.add(sample_id)
            else:
                samples_available = False
            analysis_unit_id = _native_identity(sample.get("analysisunitid"))
            if analysis_unit_id:
                analysis_unit_ids.add(analysis_unit_id)
            else:
                analysis_units_available = False
            merge_age_ranges(age_ranges_by_units, sample.get("ages"))
            datum = sample.get("datum")
            if not isinstance(datum, list):
                taxa_available = False
                continue
            for item in datum:
                if not isinstance(item, dict):
                    taxa_available = False
                    continue
                taxon_key = _native_taxon_key(item)
                if taxon_key is not None:
                    taxon_keys.add(taxon_key)
                else:
                    taxa_available = False

    row["sample_count"] = len(sample_ids) if samples_available else None
    row["analysis_unit_count"] = (
        len(analysis_unit_ids) if analysis_units_available else None
    )
    row["chronology_count"] = len(chronology_ids) if chronologies_available else None
    row["taxon_count"] = len(taxon_keys) if taxa_available else None
    if not samples_available or not analysis_units_available or not taxa_available:
        row["count_availability_schema"] = COUNT_AVAILABILITY_SCHEMA
    else:
        row.pop("count_availability_schema", None)
    row["age_ranges"] = sorted(
        age_ranges_by_units.values(),
        key=lambda item: clean_optional_text(item.get("units")),
    )


def count_neotoma_dataset_samples(dataset: dict[str, object]) -> int | None:
    """Count unique samples in one Neotoma dataset payload."""
    samples = dataset.get("samples")
    if not isinstance(samples, list) or any(
        not isinstance(sample, dict) or not _native_identity(sample.get("sampleid"))
        for sample in samples
    ):
        return None
    return len(
        {
            _native_identity(sample.get("sampleid"))
            for sample in samples
            if isinstance(sample, dict) and _native_identity(sample.get("sampleid"))
        }
    )


def count_neotoma_dataset_analysis_units(dataset: dict[str, object]) -> int | None:
    """Count unique analysis units in one Neotoma dataset payload."""
    samples = dataset.get("samples")
    if not isinstance(samples, list) or any(
        not isinstance(sample, dict)
        or not _native_identity(sample.get("analysisunitid"))
        for sample in samples
    ):
        return None
    return len(
        {
            _native_identity(sample.get("analysisunitid"))
            for sample in samples
            if isinstance(sample, dict)
            and _native_identity(sample.get("analysisunitid"))
        }
    )


def count_neotoma_dataset_chronologies(dataset: dict[str, object]) -> int | None:
    """Count unique chronologies in one Neotoma dataset payload."""
    population = dataset.get("chronologies")
    if not isinstance(population, list) or any(
        not isinstance(row, dict) or not chronology_key(row) for row in population
    ):
        return None
    return len({chronology_key(chronology) for chronology in population})


def count_neotoma_dataset_taxa(dataset: dict[str, object]) -> int | None:
    """Count unique taxa in one Neotoma dataset payload."""
    samples = dataset.get("samples")
    if not isinstance(samples, list):
        return None
    taxon_keys: set[tuple[str, str]] = set()
    for sample in samples:
        if not isinstance(sample, dict):
            return None
        datum = sample.get("datum")
        if not isinstance(datum, list):
            return None
        for item in datum:
            if not isinstance(item, dict):
                return None
            taxon_key = _native_taxon_key(item)
            if taxon_key is not None:
                taxon_keys.add(taxon_key)
            else:
                return None
    return len(taxon_keys)


def chronology_key(chronology: dict[str, object]) -> str:
    """Build a stable identity key for one chronology payload."""
    value = chronology.get("chronologyid")
    if value is None:
        nested = chronology.get("chronology")
        value = nested.get("chronologyid") if isinstance(nested, dict) else None
    try:
        return str(positive_native_id(value, allow_decimal_text=True))
    except ValueError:
        return ""
