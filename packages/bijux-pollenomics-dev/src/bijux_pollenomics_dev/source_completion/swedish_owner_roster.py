"""Bind Swedish physical-site holdouts to their admitted native sample records."""

from __future__ import annotations

import hashlib
import math
from typing import Any

from .swedish_site_identity import point_geometry

SCHEMA = "swedish-direct-pollen-owner-roster.v1"
_DESIGN_SITE_FIELDS = ("site_id", "record_id", "group_id", "latitude", "longitude")
_CALIBRATED_BP = "Calibrated radiocarbon years BP"


def _selected_chronology(
    collection: dict[str, Any], dataset_id: str
) -> tuple[int, str]:
    selected = collection.get("defaultchronology")
    wrappers = collection.get("chronologies")
    if not isinstance(wrappers, list) or any(
        not isinstance(row, dict) or not isinstance(row.get("chronology"), dict)
        for row in wrappers
    ):
        raise ValueError(
            f"Swedish dataset {dataset_id} has invalid native chronologies"
        )
    models = [row["chronology"] for row in wrappers]
    matches = [row for row in models if row.get("chronologyid") == selected]
    if (
        type(selected) is not int
        or selected <= 0
        or len(matches) != 1
        or type(matches[0]["chronologyid"]) is not int
        or not isinstance(matches[0].get("chronology"), dict)
    ):
        raise ValueError(
            f"Swedish dataset {dataset_id} has no unique native chronology owner"
        )
    model = matches[0]["chronology"]
    name = model.get("chronologyname")
    if (
        not isinstance(name, str)
        or not name.strip()
        or model.get("modelagetype") != _CALIBRATED_BP
        or model.get("isdefault") is not True
        or any(
            isinstance(other.get("chronology"), dict)
            and other["chronology"].get("isdefault") is True
            for other in models
            if other is not matches[0]
        )
    ):
        raise ValueError(
            f"Swedish dataset {dataset_id} has an ambiguous or unqualified chronology"
        )
    return selected, name


def _design_site(
    design: dict[str, Any], captured: dict[str, Any], dataset: str
) -> None:
    if (
        not isinstance(design, dict)
        or any(design.get(key) != captured.get(key) for key in _DESIGN_SITE_FIELDS)
        or any(
            type(design.get(key)) not in (int, float)
            for key in ("latitude", "longitude")
        )
    ):
        raise ValueError(
            f"Swedish dataset {dataset} design differs from its native owner or coordinate"
        )


def _require_prepared_design(
    config: dict[str, Any], manifest: dict[str, Any], config_raw: bytes
) -> None:
    metadata = manifest.get("source_site_metadata")
    sites = config["sites"]
    prepared = manifest.get("prepared_profile_sha256")
    if (
        manifest.get("config_sha256") != hashlib.sha256(config_raw).hexdigest()
        or not isinstance(metadata, dict)
        or set(sites) != set(metadata)
        or not isinstance(prepared, dict)
        or set(sites) != set(prepared)
    ):
        raise ValueError("Swedish prepared design or source site census differs")
    for dataset, site in sites.items():
        captured = metadata[dataset]
        if not isinstance(captured, dict):
            raise ValueError(
                f"Swedish dataset {dataset} source site metadata is invalid"
            )
        _design_site(site, captured, dataset)


def _require_owner_design(config: dict[str, Any], roster: dict[str, Any]) -> None:
    sites = config["sites"]
    if roster.get("schema_version") != SCHEMA or not isinstance(
        roster.get("sites"), dict
    ):
        raise ValueError("Swedish owner roster schema differs")
    if roster.get("common_bins") != [
        str(value) for value in sorted(config["common_age_bin_ids"])
    ]:
        raise ValueError("Swedish declared common bins differ")
    represented = set()
    for owner, site in roster["sites"].items():
        for dataset in site["datasets"]:
            if dataset not in sites or dataset in represented:
                raise ValueError("Swedish physical-site fold roster differs")
            represented.add(dataset)
            _design_site(
                sites[dataset],
                {
                    "site_id": owner,
                    "record_id": f"neotoma-dataset:{dataset}",
                    "group_id": site["group_id"],
                    "latitude": site["latitude"],
                    "longitude": site["longitude"],
                },
                dataset,
            )
    if represented != set(sites):
        raise ValueError("Swedish physical-site fold roster differs")


def native_site_metadata(
    dataset_id: str, spec: dict[str, str], site: dict[str, Any]
) -> dict[str, Any]:
    """Read count-free point and chronology identities from the selected source."""
    point = point_geometry(site)
    if point is None:
        raise ValueError(f"Swedish dataset {dataset_id} has no source WGS84 point")
    longitude, latitude = point
    chronology_id, chronology_name = _selected_chronology(
        site["collectionunit"], dataset_id
    )
    return {
        "site_id": spec["site_id"],
        "record_id": f"neotoma-dataset:{dataset_id}",
        "group_id": f"neotoma-site:{spec['site_id']}",
        "latitude": latitude,
        "longitude": longitude,
        "collection_unit_id": spec["collection_unit_id"],
        "chronology_id": str(chronology_id),
        "chronology_name": chronology_name,
    }


def validate_source_sample_roster(
    roster: dict[str, Any], profiles: dict[str, dict[str, Any]]
) -> None:
    """Reconcile distinct native contributors with their prepared dataset and bin."""
    if not isinstance(roster, dict) or set(roster) != set(profiles):
        raise ValueError("Swedish source sample dataset roster differs")
    seen_samples: set[int] = set()
    seen_units: set[int] = set()
    for dataset, profile in profiles.items():
        bins = roster[dataset]
        if not isinstance(bins, dict) or not set(profile["bins"]).issubset(bins):
            raise ValueError("Swedish source sample bin roster differs")
        sample_count = 0
        for bin_id, owners in bins.items():
            if not isinstance(owners, list) or not owners:
                raise ValueError("Swedish source sample bin has no native owners")
            for owner in owners:
                if (
                    not isinstance(owner, list)
                    or len(owner) != 2
                    or any(type(value) is not int or value <= 0 for value in owner)
                    or owner[0] in seen_samples
                    or owner[1] in seen_units
                ):
                    raise ValueError(
                        "Swedish source sample or analysis-unit roster overlaps"
                    )
                seen_samples.add(owner[0])
                seen_units.add(owner[1])
            sample_count += len(owners)
            prepared = profile["bins"].get(bin_id)
            if prepared is not None and len(owners) != prepared["sample_count"]:
                raise ValueError(
                    "Swedish prepared effort differs from source sample owners"
                )
        if sample_count != profile["sample_count"]:
            raise ValueError(
                "Swedish prepared dataset effort differs from source sample owners"
            )


def owner_roster(profiles: dict[str, dict[str, Any]], bins: set[str]) -> dict[str, Any]:
    """Build metadata-only ownership, refusing repeated samples and analysis units.

    Source-record identity is not evidence that physically distinct samples or
    independent sediment sequences were collected.
    """
    if not profiles or not bins:
        raise ValueError("Swedish owner roster must have datasets and bins")
    owners: dict[str, dict[str, Any]] = {}
    seen_samples: set[int] = set()
    seen_units: set[int] = set()
    for dataset, profile in sorted(profiles.items()):
        site = profile.get("site_id")
        latitude, longitude = profile.get("latitude"), profile.get("longitude")
        if (
            not isinstance(dataset, str)
            or not dataset
            or profile.get("dataset_id") != dataset
            or not isinstance(site, str)
            or not site
            or profile.get("group_id") != f"neotoma-site:{site}"
            or isinstance(latitude, bool)
            or not isinstance(latitude, (float, int))
            or isinstance(longitude, bool)
            or not isinstance(longitude, (float, int))
            or not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
        ):
            raise ValueError("Swedish dataset owner or coordinate differs")
        owner = owners.setdefault(
            site,
            {
                "group_id": profile["group_id"],
                "latitude": latitude,
                "longitude": longitude,
                "datasets": {},
                "analysis_units": {},
            },
        )
        if owner["latitude"] != latitude or owner["longitude"] != longitude:
            raise ValueError("Swedish physical-site coordinates conflict")
        rows: dict[str, list[int]] = {}
        units_by_bin: dict[str, list[int]] = {}
        for bin_id, observed in profile["bins"].items():
            sample_ids = observed.get("native_sample_ids")
            unit_ids = observed.get("native_analysis_unit_ids")
            if (
                not isinstance(sample_ids, list)
                or not sample_ids
                or any(type(value) is not int or value <= 0 for value in sample_ids)
                or len(sample_ids) != observed.get("sample_count")
                or len(set(sample_ids)) != len(sample_ids)
                or seen_samples.intersection(sample_ids)
            ):
                raise ValueError("Swedish native sample roster overlaps or differs")
            if (
                not isinstance(unit_ids, list)
                or len(unit_ids) != len(sample_ids)
                or any(type(value) is not int or value <= 0 for value in unit_ids)
                or len(set(unit_ids)) != len(unit_ids)
                or seen_units.intersection(unit_ids)
            ):
                raise ValueError(
                    "Swedish native analysis-unit roster overlaps or differs"
                )
            seen_samples.update(sample_ids)
            seen_units.update(unit_ids)
            rows[bin_id] = sorted(sample_ids)
            units_by_bin[bin_id] = sorted(unit_ids)
        if not bins.issubset(rows):
            raise ValueError("Swedish dataset bin roster is incomplete")
        owner["datasets"][dataset] = rows
        owner["analysis_units"][dataset] = units_by_bin
    return {
        "schema_version": SCHEMA,
        "sites": owners,
        "common_bins": sorted(bins, key=int),
    }


def held_out_site(
    roster: dict[str, Any], target_dataset: str
) -> tuple[str, tuple[str, ...], dict[str, tuple[str, ...]]]:
    """Withhold every dataset owned by the selected physical site."""
    if roster.get("schema_version") != SCHEMA or not isinstance(
        roster.get("sites"), dict
    ):
        raise ValueError("Swedish owner roster schema differs")
    common = roster.get("common_bins")
    if (
        not isinstance(common, list)
        or not common
        or any(
            not isinstance(value, str)
            or not value.lstrip("-").isdigit()
            or str(int(value)) != value
            for value in common
        )
        or len(set(common)) != len(common)
        or any(
            not isinstance(site, str) or not isinstance(entry, dict)
            for site, entry in roster["sites"].items()
        )
    ):
        raise ValueError("Swedish owner roster is invalid")
    target_site = None
    all_datasets: set[str] = set()
    all_samples: set[int] = set()
    all_units: set[int] = set()
    assignments: dict[str, tuple[str, ...]] = {}
    for site, entry in sorted(roster["sites"].items()):
        datasets = entry.get("datasets")
        analysis_units = entry.get("analysis_units")
        if (
            not isinstance(site, str)
            or not site
            or entry.get("group_id") != f"neotoma-site:{site}"
            or not isinstance(datasets, dict)
            or not datasets
            or any(not isinstance(dataset, str) or not dataset for dataset in datasets)
            or not isinstance(analysis_units, dict)
            or set(analysis_units) != set(datasets)
        ):
            raise ValueError("Swedish owner roster is invalid")
        assignments[site] = tuple(sorted(datasets))
        if all_datasets.intersection(datasets):
            raise ValueError("Swedish dataset has conflicting owners")
        all_datasets.update(datasets)
        for dataset, bins in datasets.items():
            if not isinstance(bins, dict) or not set(common).issubset(bins):
                raise ValueError("Swedish dataset bin roster is incomplete")
            if not isinstance(analysis_units[dataset], dict) or set(
                analysis_units[dataset]
            ) != set(bins):
                raise ValueError("Swedish analysis-unit bin roster differs")
            for bin_id, samples in bins.items():
                if (
                    not isinstance(samples, list)
                    or not samples
                    or any(type(x) is not int or x <= 0 for x in samples)
                    or len(samples) != len(set(samples))
                    or all_samples.intersection(samples)
                ):
                    raise ValueError("Swedish native sample roster overlaps or differs")
                all_samples.update(samples)
                units = analysis_units[dataset][bin_id]
                if (
                    not isinstance(units, list)
                    or len(units) != len(samples)
                    or any(type(value) is not int or value <= 0 for value in units)
                    or len(set(units)) != len(units)
                    or all_units.intersection(units)
                ):
                    raise ValueError(
                        "Swedish native analysis-unit roster overlaps or differs"
                    )
                all_units.update(units)
        if target_dataset in datasets:
            target_site = site
    if target_site is None:
        raise ValueError("Swedish target dataset is not admitted")
    target = assignments.pop(target_site)
    return target_site, target, assignments


def training_sites(
    roster: dict[str, Any],
    target_dataset: str,
    profiles: dict[str, dict[str, Any]],
    taxa: tuple[str, ...],
) -> tuple[str, tuple[str, ...], dict[str, dict[str, Any]]]:
    """Pool disjoint admitted count records within each training site and bin."""
    target_site, target_datasets, assignments = held_out_site(roster, target_dataset)
    expected = {dataset for members in assignments.values() for dataset in members}
    if set(profiles) != expected or not taxa or len(set(taxa)) != len(taxa):
        raise ValueError("Swedish training dataset or taxon roster differs")
    result: dict[str, dict[str, Any]] = {}
    for site, datasets in assignments.items():
        source = roster["sites"][site]
        grouped_bins = {}
        for bin_id in roster["common_bins"]:
            counts = dict.fromkeys(taxa, 0)
            for dataset in datasets:
                profile = profiles[dataset]
                if (
                    profile.get("dataset_id") != dataset
                    or profile.get("site_id") != site
                    or profile.get("group_id") != source["group_id"]
                    or profile.get("latitude") != source["latitude"]
                    or profile.get("longitude") != source["longitude"]
                ):
                    raise ValueError("Swedish training source owner differs")
                observed = profile["bins"][bin_id]
                if (
                    sorted(observed.get("native_sample_ids", []))
                    != source["datasets"][dataset][bin_id]
                    or sorted(observed.get("native_analysis_unit_ids", []))
                    != source["analysis_units"][dataset][bin_id]
                    or observed.get("sample_count")
                    != len(source["datasets"][dataset][bin_id])
                    or set(observed["counts"]) != set(taxa)
                    or any(
                        type(value) is not int or value < 0
                        for value in observed["counts"].values()
                    )
                ):
                    raise ValueError("Swedish training sample or taxon roster differs")
                for taxon in taxa:
                    counts[taxon] += observed["counts"][taxon]
            if sum(counts.values()) <= 0:
                raise ValueError("Swedish training site has an empty count bin")
            grouped_bins[bin_id] = counts
        result[site] = {
            "group_id": source["group_id"],
            "latitude": source["latitude"],
            "longitude": source["longitude"],
            "dataset_ids": datasets,
            "bins": grouped_bins,
        }
    return target_site, target_datasets, result
