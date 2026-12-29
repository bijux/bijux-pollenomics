"""Prepare and run a grouped direct-pollen prediction on three EPD datasets."""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Callable
import csv
from dataclasses import dataclass
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
from statistics import median
from typing import Any, Literal

from bijux_pollenomics.analysis.lra_validation.baselines import predict_spatial_baseline
from bijux_pollenomics.analysis.lra_validation.contracts import Fold
from bijux_pollenomics.analysis.lra_validation.metrics import (
    hellinger_distance,
    score_pollen,
)
from bijux_pollenomics.analysis.lra_validation.spatial import (
    SiteCoordinate,
    SpatialConfig,
    fit_spatial_model,
    half_count_composition,
)
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics.collection.sources.neotoma import (
    is_native_pollen,
    require_neotoma_point_age,
    validate_neotoma_selected_download,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .pollen_reconstruction.swedish_score_review import (
    _json_unique,
    frozen_predictions,
    ordered_fold_rows,
)
from .swedish_owner_roster import (
    SCHEMA as OWNER_ROSTER_SCHEMA,
)
from .swedish_owner_roster import (
    _design_site,
    _require_owner_design,
    _require_prepared_design,
    held_out_site,
    native_site_metadata,
    owner_roster,
    training_sites,
    validate_source_sample_roster,
)

DATASETS = {
    "19913": {
        "label": "Abborrtjärnen",
        "site_id": "13338",
        "collection_unit_id": "14910",
        "dataset_type": "pollen",
        "database": "European Pollen Database",
        "part": "part-004.json",
    },
    "53995": {
        "label": "Bussjösjön",
        "site_id": "28869",
        "collection_unit_id": "39238",
        "dataset_type": "pollen",
        "database": "European Pollen Database",
        "part": "part-008.json",
    },
    "54001": {
        "label": "Bökesjön",
        "site_id": "28872",
        "collection_unit_id": "39241",
        "dataset_type": "pollen",
        "database": "European Pollen Database",
        "part": "part-008.json",
    },
}
BASELINE_METHODS: tuple[
    Literal["training_mean"],
    Literal["nearest_site"],
    Literal["inverse_distance_squared"],
] = ("training_mean", "nearest_site", "inverse_distance_squared")
METHODS = BASELINE_METHODS + ("clr_rbf_ridge",)
AGE_WIDTH = 500
_CALIBRATED_BP = "Calibrated radiocarbon years BP"
_TRAINING_DISTANCE_DECLARATIONS = frozenset(
    {
        "median positive pairwise distance among the two outer-training sites, recomputed per bin and fold",
        "median positive pairwise training distance",
    }
)


def _dataset_specs(config: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Resolve explicit v3 source identities without changing the fixed legacy cohort."""
    if config.get("owner_roster_schema") != OWNER_ROSTER_SCHEMA:
        return DATASETS
    result: dict[str, dict[str, str]] = {}
    for dataset, metadata in config["sites"].items():
        source = metadata.get("source", DATASETS.get(dataset))
        if not isinstance(source, dict):
            raise ValueError("Swedish dataset source identity is missing")
        site = metadata.get("site_id")
        collection = source.get("collection_unit_id")
        part = source.get("part")
        label = metadata.get("label")
        if (
            not isinstance(dataset, str)
            or not re.fullmatch(r"[1-9][0-9]*", dataset)
            or not isinstance(site, str)
            or not re.fullmatch(r"[1-9][0-9]*", site)
            or not isinstance(collection, str)
            or not re.fullmatch(r"[1-9][0-9]*", collection)
            or not isinstance(part, str)
            or not re.fullmatch(r"part-[0-9]+\.json", part)
            or not isinstance(label, str)
            or not label
            or source.get("dataset_type") != "pollen"
            or source.get("database") != "European Pollen Database"
            or (
                dataset in DATASETS
                and (
                    site != DATASETS[dataset]["site_id"]
                    or collection != DATASETS[dataset]["collection_unit_id"]
                    or part != DATASETS[dataset]["part"]
                )
            )
        ):
            raise ValueError("Swedish dataset source identity differs")
        result[dataset] = {
            "label": label,
            "site_id": site,
            "collection_unit_id": collection,
            "dataset_type": "pollen",
            "database": "European Pollen Database",
            "part": part,
        }
    if not result:
        raise ValueError("Swedish dataset source roster is empty")
    return result


def _training_scale(
    config: dict[str, Any], target_id: str, training: dict[str, dict[str, Any]]
) -> tuple[float, dict[str, Any]]:
    """Bind the declared WGS84 scale to distinct outer-training identities."""
    sites = config["sites"]
    declaration = config["fixed_clr_rbf"]
    if (
        set(sites) != set(DATASETS)
        or target_id not in sites
        or set(training) != set(sites) - {target_id}
        or len(training) != 2
        or declaration.get("distance_scale") not in _TRAINING_DISTANCE_DECLARATIONS
        or declaration.get("ridge_penalty") != 0.01
        or declaration.get("training_zero_handling")
        != "add 0.5 to each declared training taxon only"
        or declaration.get("target_zero_handling", "none") != "none"
        or sites[target_id].get("site_id") != DATASETS[target_id]["site_id"]
    ):
        raise ValueError("Swedish training-scale design or target partition differs")
    groups: set[str] = set()
    locations: dict[str, SiteCoordinate] = {}
    for dataset_id, profile in training.items():
        declared = sites[dataset_id]
        if (
            profile.get("dataset_id") != dataset_id
            or profile.get("site_id") != declared.get("site_id")
            or profile.get("record_id") != declared.get("record_id")
            or profile.get("group_id") != declared.get("group_id")
            or profile.get("latitude") != declared.get("latitude")
            or profile.get("longitude") != declared.get("longitude")
            or declared.get("site_id") != DATASETS[dataset_id]["site_id"]
        ):
            raise ValueError("Swedish training identity or coordinate differs")
        groups.add(profile["group_id"])
        locations[dataset_id] = SiteCoordinate(
            profile["latitude"], profile["longitude"]
        )
    if len(groups) != len(training) or sites[target_id]["group_id"] in groups:
        raise ValueError("Swedish outer training groups are not distinct from target")
    ids = sorted(locations)
    for left, right in combinations(ids, 2):
        a, b = locations[left], locations[right]
        if a.latitude == b.latitude and (
            a.longitude == b.longitude
            or abs(a.longitude - b.longitude) == 360
            or abs(a.latitude) == 90
        ):
            raise ValueError("Swedish outer-training sites share one WGS84 point")
    distances = [
        distance_km(locations[left], locations[right])
        for left, right in combinations(ids, 2)
    ]
    positive = [value for value in distances if math.isfinite(value) and value > 0]
    if len(positive) != len(distances) or not positive:
        raise ValueError("Swedish outer-training distance must be finite and positive")
    return median(positive), {
        "rule": "median-positive-pairwise-outer-training-wgs84-km",
        "target_dataset_id": target_id,
        "target_site_id": sites[target_id]["site_id"],
        "training_dataset_ids": ids,
        "training_site_ids": [sites[key]["site_id"] for key in ids],
        "training_group_ids": [sites[key]["group_id"] for key in ids],
        "pairwise_distances_km": distances,
    }


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _records(
    data_root: Path,
    specs: dict[str, dict[str, str]] = DATASETS,
    *,
    decode: Callable[[bytes], dict[str, Any]] = _json_unique,
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    wanted = set(specs)
    result: dict[str, dict[str, Any]] = {}
    source_hashes = {}
    for part in sorted({spec["part"] for spec in specs.values()}):
        raw = read_regular_file(data_root / part, max_bytes=128 * 1024**2)
        source_hashes[part] = hashlib.sha256(raw).hexdigest()
        payload = decode(raw)
        for row in payload["rows"]:
            site = row["site"]
            dataset = site.get("dataset", {})
            dataset_id = str(dataset.get("datasetid"))
            if dataset_id not in wanted:
                continue
            spec = specs[dataset_id]
            validate_neotoma_selected_download(
                row,
                expected_dataset_id=int(dataset_id),
                expected_site_id=int(spec["site_id"]),
                expected_collection_unit_id=int(spec["collection_unit_id"]),
                expected_dataset_type=spec["dataset_type"],
                expected_database=spec["database"],
            )
            if dataset_id in result:
                raise ValueError(f"duplicate Neotoma dataset {dataset_id}")
            result[dataset_id] = {"site": site, "dataset": dataset}
    if set(result) != wanted:
        raise ValueError(f"expected datasets {sorted(wanted)}, got {sorted(result)}")
    return result, source_hashes


@dataclass(frozen=True)
class _NativePreparation:
    profiles: dict[str, dict[str, Any]]
    cohort: list[dict[str, Any]]
    exclusions: list[dict[str, Any]]
    taxa: tuple[str, ...]
    common_bins: set[str]
    source_hashes: dict[str, str]
    site_metadata: dict[str, dict[str, Any]]
    sample_roster: dict[str, dict[str, list[list[int]]]]


def _prepare_profiles(data_root: Path, config: dict[str, Any]) -> _NativePreparation:
    """Reconcile source-owned native counts and time support before serializing."""
    roster_schema = config.get("owner_roster_schema")
    if roster_schema not in (None, OWNER_ROSTER_SCHEMA):
        raise ValueError("Unknown Swedish owner roster schema")
    taxa = tuple(config["closed_taxa"])
    if len(taxa) != 16 or len(set(taxa)) != len(taxa):
        raise ValueError(
            "the declared exact-name denominator must contain 16 unique taxa"
        )
    specs = _dataset_specs(config)
    if set(config["sites"]) != set(specs):
        raise ValueError("Swedish design dataset roster differs from source")
    records, source_hashes = _records(data_root, specs)
    site_metadata = {}
    sample_roster = {}
    inventory_rows: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    native_taxa_by_dataset: dict[str, set[str]] = {}
    sample_totals: dict[str, int] = defaultdict(int)
    closed_totals: dict[str, int] = defaultdict(int)
    site_profiles: dict[str, dict[str, Any]] = {}
    seen_samples: set[int] = set()
    seen_analysis_units: set[int] = set()

    for dataset_id, spec in specs.items():
        record = records[dataset_id]
        site, dataset = record["site"], record["dataset"]
        if (
            dataset.get("datasettype") != "pollen"
            or dataset.get("database") != "European Pollen Database"
        ):
            raise ValueError(f"unexpected source identity for dataset {dataset_id}")
        collection = site["collectionunit"]
        nested = collection["dataset"]
        if str(site["siteid"]) != spec["site_id"]:
            raise ValueError(f"site ID changed for dataset {dataset_id}")
        metadata = native_site_metadata(dataset_id, spec, site)
        _design_site(config["sites"][dataset_id], metadata, dataset_id)
        site_metadata[dataset_id] = metadata
        longitude, latitude = metadata["longitude"], metadata["latitude"]
        chronology_id = int(metadata["chronology_id"])
        chronology_name = metadata["chronology_name"]
        bin_counts: dict[str, dict[str, int]] = defaultdict(
            lambda: dict.fromkeys(taxa, 0)
        )
        bin_all: dict[str, int] = defaultdict(int)
        bin_samples: dict[str, int] = defaultdict(int)
        bin_sample_ids: dict[str, list[int]] = defaultdict(list)
        bin_analysis_unit_ids: dict[str, list[int]] = defaultdict(list)
        all_taxa: set[str] = set()
        ages: list[float] = []
        sample_count = 0
        for sample_index, sample in enumerate(nested["samples"]):
            sample_count += 1
            age_rows = sample.get("ages", [])
            if len(age_rows) != 1:
                raise ValueError(
                    f"dataset {dataset_id} sample {sample_index} has {len(age_rows)} age rows"
                )
            age = age_rows[0]
            if (
                age.get("agetype") != _CALIBRATED_BP
                or age.get("age") is None
                or type(age.get("chronologyid")) is not int
                or age["chronologyid"] != chronology_id
                or age.get("chronologyname") != chronology_name
            ):
                raise ValueError(
                    f"Swedish dataset {dataset_id} sample {sample.get('sampleid')} differs from its selected calibrated BP chronology"
                )
            point = require_neotoma_point_age(
                age["age"],
                younger_bp=age.get("ageyounger"),
                older_bp=age.get("ageolder"),
                allow_negative_bp=True,
            )
            ages.append(float(point))
            if age.get("ageolder") is not None or age.get("ageyounger") is not None:
                raise ValueError(
                    "unexpected sample age bounds; update uncertainty accounting"
                )
            bin_id = str(int(float(point) // AGE_WIDTH))
            sample_id = sample.get("sampleid")
            analysis_unit_id = sample.get("analysisunitid")
            if (
                type(sample_id) is not int
                or sample_id <= 0
                or type(analysis_unit_id) is not int
                or analysis_unit_id <= 0
                or sample_id in seen_samples
                or analysis_unit_id in seen_analysis_units
            ):
                raise ValueError(
                    "Swedish native sample or analysis-unit identity repeats or is invalid"
                )
            seen_samples.add(sample_id)
            seen_analysis_units.add(analysis_unit_id)
            bin_sample_ids[bin_id].append(sample_id)
            bin_analysis_unit_ids[bin_id].append(analysis_unit_id)
            if roster_schema is not None:
                bin_counts[bin_id]
            seen: set[str] = set()
            sample_all = 0
            for datum in sample.get("datum", []):
                if datum.get("units") != "NISP" or not is_native_pollen(
                    datum.get("element"), datum.get("elementtype")
                ):
                    continue
                name, value = datum.get("variablename"), datum.get("value")
                if not isinstance(name, str) or type(value) is not int or value < 0:
                    raise ValueError("invalid native NISP pollen datum")
                if name in seen:
                    raise ValueError(f"duplicate taxon datum in one sample: {name}")
                seen.add(name)
                all_taxa.add(name)
                sample_all += value
                if name in taxa:
                    bin_counts[bin_id][name] += value
                else:
                    exclusions.append(
                        {
                            "dataset_id": dataset_id,
                            "site_id": spec["site_id"],
                            "site": spec["label"],
                            "age_bin_index": bin_id,
                            "age_bin_lower_cal_bp": int(bin_id) * AGE_WIDTH,
                            "age_bin_upper_cal_bp_exclusive": (int(bin_id) + 1)
                            * AGE_WIDTH,
                            "taxon_native": name,
                            "excluded_nisp_count": value,
                            "reason": "outside exact-name shared 16-taxon subcomposition",
                        }
                    )
            if sample_all <= 0:
                raise ValueError(
                    f"dataset {dataset_id} sample {sample_index} has no positive pollen NISP"
                )
            bin_all[bin_id] += sample_all
            bin_samples[bin_id] += 1
            sample_totals[dataset_id] += sample_all
            closed_totals[dataset_id] += sum(
                datum["value"]
                for datum in sample.get("datum", [])
                if datum.get("units") == "NISP"
                and is_native_pollen(datum.get("element"), datum.get("elementtype"))
                and datum.get("variablename") in taxa
            )
        native_taxa_by_dataset[dataset_id] = all_taxa
        sample_roster[dataset_id] = {
            bin_id: sorted(
                [sample_id, unit_id]
                for sample_id, unit_id in zip(
                    samples, bin_analysis_unit_ids[bin_id], strict=True
                )
            )
            for bin_id, samples in bin_sample_ids.items()
        }
        doi = dataset.get("doi", [])
        citation = dataset.get("datasetpi", [])
        site_profiles[dataset_id] = {
            "dataset_id": dataset_id,
            "site_id": spec["site_id"],
            "site": spec["label"],
            "record_id": f"neotoma-dataset:{dataset_id}",
            "group_id": f"neotoma-site:{spec['site_id']}",
            "latitude": latitude,
            "longitude": longitude,
            "chronology_id": str(chronology_id),
            "chronology_name": chronology_name,
            "sample_count": sample_count,
            "age_min_cal_bp": min(ages),
            "age_max_cal_bp": max(ages),
            "sample_age_bounds_present": False,
            "collection_date": collection.get("colldate"),
            "collection_unit": collection.get("handle"),
            "dataset_doi": doi,
            "dataset_pi": [
                f"{person.get('firstname', '')} {person.get('familyname', '')}".strip()
                for person in citation
            ],
            "all_taxa_native": sorted(all_taxa),
            "all_nisp_count": sample_totals[dataset_id],
            "closed_nisp_count": closed_totals[dataset_id],
            "bins": {
                key: {
                    "counts": values,
                    "all_nisp_count": bin_all[key],
                    "sample_count": bin_samples[key],
                    "closed_nisp_count": sum(values.values()),
                    **(
                        {
                            "native_sample_ids": bin_sample_ids[key],
                            "native_analysis_unit_ids": bin_analysis_unit_ids[key],
                        }
                        if roster_schema is not None
                        else {}
                    ),
                }
                for key, values in sorted(
                    bin_counts.items(), key=lambda item: int(item[0])
                )
            },
        }
        inventory_rows.append(
            {
                "site": spec["label"],
                "neotoma_dataset_id": dataset_id,
                "neotoma_site_id": spec["site_id"],
                "collection_unit": collection.get("handle"),
                "source_file": f"data/neotoma/raw/neotoma_pollen_dataset_downloads/{spec['part']}",
                "source_database": dataset["database"],
                "dataset_doi": ";".join(doi),
                "dataset_pi": ";".join(site_profiles[dataset_id]["dataset_pi"]),
                "collection_date": collection.get("colldate"),
                "latitude_wgs84": latitude,
                "longitude_wgs84": longitude,
                "chronology_id": str(chronology_id),
                "chronology_name": chronology_name,
                "age_units": "Calibrated radiocarbon years BP",
                "age_point_min_cal_bp": min(ages),
                "age_point_max_cal_bp": max(ages),
                "sample_age_uncertainty": "not supplied; older/younger bounds null",
                "sample_count": sample_count,
                "native_nisp_count": sample_totals[dataset_id],
                "closed_taxon_nisp_count": closed_totals[dataset_id],
                "excluded_nisp_count": sample_totals[dataset_id]
                - closed_totals[dataset_id],
                "closed_taxon_share": closed_totals[dataset_id]
                / sample_totals[dataset_id],
                "allowed_use": "EPD via public Neotoma: CC BY 4.0 with Neotoma, EPD and original investigator attribution",
                "pollen_ready": "yes for declared direct-pollen exploratory analysis",
                "lra_ready": "no: basin geometry, PPE, fall speed and dispersal profile not admitted",
                "basin_radius": "unresolved; not required by center-distance direct-pollen method",
                "ppe_fall_speed": "unresolved; not used by direct-pollen method",
            }
        )

    shared_native_taxa = set.intersection(*native_taxa_by_dataset.values())
    if shared_native_taxa != set(taxa):
        raise ValueError(
            "declared closed denominator differs from exact native taxon-name intersection"
        )
    common_bins = set.intersection(
        *(set(profile["bins"]) for profile in site_profiles.values())
    )
    if sorted(map(int, common_bins)) != sorted(config["common_age_bin_ids"]):
        raise ValueError(
            "declared common age bins differ from the prepared native chronology support"
        )
    if any(
        profile["bins"][bin_id]["closed_nisp_count"] <= 0
        for profile in site_profiles.values()
        for bin_id in common_bins
    ):
        raise ValueError(
            "shared age bin has zero count on the declared closed taxon axis"
        )

    return _NativePreparation(
        site_profiles,
        inventory_rows,
        exclusions,
        taxa,
        common_bins,
        source_hashes,
        site_metadata,
        sample_roster,
    )


def prepare(data_root: Path, workdir: Path, config_path: Path) -> str:
    """Prepare grouped Swedish source observations and fold identities."""
    config_raw = read_regular_file(config_path, max_bytes=128_000)
    config = _json_unique(config_raw)
    preparation = _prepare_profiles(data_root, config)
    site_profiles = preparation.profiles
    inventory_rows = preparation.cohort
    exclusions = preparation.exclusions
    taxa = preparation.taxa
    roster_schema = config.get("owner_roster_schema")
    if roster_schema is not None:
        roster = owner_roster(site_profiles, preparation.common_bins)
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "owner-roster.json").write_text(
            json.dumps(roster, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (workdir / "owner-config.json").write_bytes(config_raw)

    prepared_sha256 = {}
    for dataset_id, profile in site_profiles.items():
        target = workdir / "prepared" / f"dataset-{dataset_id}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        body = (json.dumps(profile, indent=2, sort_keys=True) + "\n").encode()
        target.write_bytes(body)
        prepared_sha256[dataset_id] = hashlib.sha256(body).hexdigest()
    _write_csv(workdir / "cohort.csv", list(inventory_rows[0]), inventory_rows)
    _write_csv(workdir / "exclusions.csv", list(exclusions[0]), exclusions)
    source_hashes = preparation.source_hashes
    manifest_body = (
        json.dumps(
            {
                "schema_version": "swedish-direct-pollen-input-manifest.v2"
                if roster_schema is not None
                else "swedish-direct-pollen-input-manifest.v1",
                "source": "Neotoma API frozen EPD downloads",
                "source_files": source_hashes,
                **(
                    {
                        "owner_roster_sha256": _sha(workdir / "owner-roster.json"),
                    }
                    if roster_schema is not None
                    else {}
                ),
                "source_site_metadata": preparation.site_metadata,
                "source_sample_roster": preparation.sample_roster,
                "prepared_profile_sha256": prepared_sha256,
                "config_sha256": hashlib.sha256(config_raw).hexdigest(),
                "runner_sha256": _sha(Path(__file__)),
                "dataset_ids": list(site_profiles),
                "taxon_denominator": taxa,
                "age_bin_width_cal_bp": AGE_WIDTH,
                "zero_interpretation": "Neotoma observed-count matrix; unlisted taxon cells are zero-filled for this explicit subcomposition, following the documented Neotoma workflow",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode()
    (workdir / "input-manifest.json").write_bytes(manifest_body)
    manifest_sha256 = hashlib.sha256(manifest_body).hexdigest()
    print(
        json.dumps(
            {
                "prepared_sites": list(site_profiles),
                "input_manifest_sha256": manifest_sha256,
                "sample_counts": {
                    key: profile["sample_count"]
                    for key, profile in site_profiles.items()
                },
                "closed_taxa": list(taxa),
                "common_bins": sorted(
                    set.intersection(*(set(x["bins"]) for x in site_profiles.values())),
                    key=int,
                ),
                "excluded_rows": len(exclusions),
                "source_hashes": source_hashes,
            },
            indent=2,
        )
    )
    return manifest_sha256


def _load_profiles(workdir: Path) -> dict[str, dict[str, Any]]:
    return {
        dataset_id: json.loads(
            (workdir / "prepared" / f"dataset-{dataset_id}.json").read_text(
                encoding="utf-8"
            )
        )
        for dataset_id in DATASETS
    }


def _validate_saved_fitted_predictions(
    saved: dict[str, Any], profiles: dict[str, dict[str, Any]], target_id: str
) -> None:
    """Recompute the declared model from training inputs before scoring it."""
    target = profiles[target_id]
    metadata = {
        key: {
            field: value[field]
            for field in ("site_id", "record_id", "group_id", "latitude", "longitude")
        }
        for key, value in profiles.items()
    }
    config = {
        "sites": metadata,
        "fixed_clr_rbf": {
            "distance_scale": "median positive pairwise training distance",
            "ridge_penalty": 0.01,
            "training_zero_handling": "add 0.5 to each declared training taxon only",
        },
    }
    train = {key: value for key, value in profiles.items() if key != target_id}
    scale, provenance = _training_scale(config, target_id, train)
    fits = [row for row in saved["fit_records"] if row.get("method") == "clr_rbf_ridge"]
    predicted = [
        row
        for row in saved["predictions"]
        if row.get("candidate_id") == "clr_rbf_ridge"
    ]
    if (
        not fits
        or len(fits) != len(predicted)
        or len({row["bin_id"] for row in fits}) != len(fits)
        or len({row["bin_id"] for row in predicted}) != len(predicted)
        or {row["bin_id"] for row in fits} != {row["bin_id"] for row in predicted}
    ):
        raise ValueError("Swedish fitted prediction denominator differs")
    coordinates = {
        item["group_id"]: SiteCoordinate(item["latitude"], item["longitude"])
        for item in train.values()
    }
    target_coordinate = SiteCoordinate(target["latitude"], target["longitude"])
    predictions_by_bin = {row["bin_id"]: row for row in predicted}
    for fit in fits:
        bin_id = str(fit["bin_id"])
        fold = Fold(
            f"swedish-neotoma-site:{target['site_id']}:bin:{bin_id}",
            tuple(item["record_id"] for item in train.values()),
            (target["record_id"],),
            tuple(item["group_id"] for item in train.values()),
            (target["group_id"],),
        )
        model = fit_spatial_model(
            fold,
            {
                item["group_id"]: half_count_composition(item["bins"][bin_id]["counts"])
                for item in train.values()
            },
            coordinates,
            config=SpatialConfig(
                scale,
                0.01,
                f"swedish-neotoma-exact-taxon-500bp:{target['site_id']}:{bin_id}",
            ),
            input_ids=fold.train_record_ids,
            dependency_graph=dict.fromkeys(fold.train_record_ids, ()),
        )
        prediction = model.predict(
            target_group_id=target["group_id"],
            coordinate=target_coordinate,
            support_id=model.config.support_id,
        )
        stored = predictions_by_bin[fit["bin_id"]]
        if (
            fit.get("length_scale_km") != scale
            or fit.get("length_scale_provenance") != provenance
            or fit.get("training_dataset_ids") != list(train)
            or fit.get("training_site_ids")
            != [item["site_id"] for item in train.values()]
            or fit.get("ridge_penalty") != 0.01
            or fit.get("zero_handling")
            != "add 0.5 to each declared training taxon only"
            or fit.get("model_sha256") != model.model_sha256
            or fit.get("prediction_sha256") != prediction.prediction_sha256
            or stored.get("target_dataset_id") != target_id
            or stored.get("target_site_id") != target["site_id"]
            or stored.get("target_coordinate_used") != target_coordinate.as_dict()
            or stored.get("training_dataset_ids") != list(train)
            or stored.get("target_outcome_input")
            != "target count profile was not opened by this prediction process"
            or stored.get("predicted_fractions") != dict(prediction.fractions)
        ):
            raise ValueError(
                "Swedish fitted prediction differs from its declared training-scale replay"
            )


def _validate_saved_baseline_predictions(
    saved: dict[str, Any], profiles: dict[str, dict[str, Any]], target_id: str
) -> None:
    """Recompute each baseline from its training observations before scoring."""
    target = profiles[target_id]
    train = {key: profiles[key] for key in sorted(profiles) if key != target_id}
    target_coordinate = SiteCoordinate(target["latitude"], target["longitude"])
    distances = {
        item["group_id"]: distance_km(
            SiteCoordinate(item["latitude"], item["longitude"]), target_coordinate
        )
        for item in train.values()
    }
    fits = {(row["bin_id"], row["method"]): row for row in saved["fit_records"]}
    for row in saved["predictions"]:
        method = row["candidate_id"]
        if method not in BASELINE_METHODS:
            continue
        bin_id = str(row["bin_id"])
        fold = Fold(
            f"swedish-neotoma-site:{target['site_id']}:bin:{bin_id}",
            tuple(item["record_id"] for item in train.values()),
            (target["record_id"],),
            tuple(item["group_id"] for item in train.values()),
            (target["group_id"],),
        )
        compositions = {
            item["group_id"]: {
                taxon: count / sum(item["bins"][bin_id]["counts"].values())
                for taxon, count in item["bins"][bin_id]["counts"].items()
            }
            for item in train.values()
        }
        output = predict_spatial_baseline(
            fold,
            compositions,
            method=method,
            input_ids=fold.train_record_ids,
            dependency_graph=dict.fromkeys(fold.train_record_ids, ()),
            distances_km=distances if method != "training_mean" else None,
            predictor_group_ids=fold.train_group_ids,
        )
        fit = fits[(row["bin_id"], method)]
        if (
            row.get("target_dataset_id") != target_id
            or row.get("target_site_id") != target["site_id"]
            or row.get("target_coordinate_used") != target_coordinate.as_dict()
            or row.get("target_outcome_input")
            != "target count profile was not opened by this prediction process"
            or row.get("training_dataset_ids") != list(train)
            or row.get("predicted_fractions") != dict(output.fractions)
            or fit.get("training_dataset_ids") != list(train)
            or fit.get("training_site_ids")
            != [item["site_id"] for item in train.values()]
            or fit.get("training_manifest_sha256") != output.training_manifest_sha256
            or fit.get("nearest_training_center_km") != min(distances.values())
        ):
            raise ValueError("Swedish baseline differs from its training-source replay")


def _fit_prediction_bin(
    fold: Fold,
    compositions: dict[str, dict[str, float]],
    counts: dict[str, dict[str, int]],
    coordinates: dict[str, SiteCoordinate],
    distances: dict[str, float],
    target_coordinate: SiteCoordinate,
    target_group: str,
    target_site: str,
    bin_id: str,
    train_ids: list[str],
    train_sites: list[str],
    scale: float,
    provenance: dict[str, Any],
) -> tuple[dict[str, dict[str, float]], list[dict[str, Any]]]:
    """Fit the fixed baseline and ridge candidates on one admitted site fold."""
    graph = dict.fromkeys(fold.train_record_ids, ())
    values: dict[str, dict[str, float]] = {}
    fits: list[dict[str, Any]] = []
    for method in BASELINE_METHODS:
        result = predict_spatial_baseline(
            fold,
            compositions,
            method=method,
            input_ids=fold.train_record_ids,
            dependency_graph=graph,
            distances_km=distances if method != "training_mean" else None,
            predictor_group_ids=fold.train_group_ids,
        )
        values[method] = dict(result.fractions)
        fits.append(
            {
                "bin_id": int(bin_id),
                "method": method,
                "training_dataset_ids": train_ids,
                "training_site_ids": train_sites,
                "training_manifest_sha256": result.training_manifest_sha256,
                "nearest_training_center_km": min(distances.values()),
            }
        )
    fitted = fit_spatial_model(
        fold,
        {group: half_count_composition(values) for group, values in counts.items()},
        coordinates,
        config=SpatialConfig(
            scale, 0.01, f"swedish-neotoma-exact-taxon-500bp:{target_site}:{bin_id}"
        ),
        input_ids=fold.train_record_ids,
        dependency_graph=graph,
    )
    model = fitted.predict(
        target_group_id=target_group,
        coordinate=target_coordinate,
        support_id=fitted.config.support_id,
    )
    values["clr_rbf_ridge"] = dict(model.fractions)
    fits.append(
        {
            "bin_id": int(bin_id),
            "method": "clr_rbf_ridge",
            "training_dataset_ids": train_ids,
            "training_site_ids": train_sites,
            "model_sha256": fitted.model_sha256,
            "prediction_sha256": model.prediction_sha256,
            "length_scale_km": scale,
            "length_scale_provenance": provenance,
            "ridge_penalty": 0.01,
            "zero_handling": "add 0.5 to each declared training taxon only",
        }
    )
    return values, fits


def _owner_prediction_payload(
    target_dataset_id: str,
    config: dict[str, Any],
    roster: dict[str, Any],
    profiles: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Reconstruct the owner fold from captured metadata and training profiles."""
    taxa = tuple(config["closed_taxa"])
    if list(taxa) != sorted(set(taxa)):
        raise ValueError("Swedish declared taxa differ")
    target_site, target_datasets, training = training_sites(
        roster, target_dataset_id, profiles, taxa
    )
    all_datasets = set(target_datasets) | profiles.keys()
    sites = config["sites"]
    if set(sites) != all_datasets or len(training) < 2:
        raise ValueError("Swedish physical-site fold roster differs")
    declaration = config["fixed_clr_rbf"]
    if (
        declaration.get("distance_scale") not in _TRAINING_DISTANCE_DECLARATIONS
        or (
            len(training) > 2
            and declaration["distance_scale"]
            != "median positive pairwise training distance"
        )
        or declaration.get("ridge_penalty") != 0.01
        or declaration.get("training_zero_handling")
        != "add 0.5 to each declared training taxon only"
        or declaration.get("target_zero_handling", "none") != "none"
    ):
        raise ValueError("Swedish training-scale declaration differs")
    train_ids = sorted(profiles)
    locations = {
        site: SiteCoordinate(item["latitude"], item["longitude"])
        for site, item in training.items()
    }
    ordered_sites = sorted(locations)
    pairs = [
        (left, right, distance_km(locations[left], locations[right]))
        for left, right in combinations(ordered_sites, 2)
    ]
    if any(not math.isfinite(km) or km <= 0 for _, _, km in pairs):
        raise ValueError("Swedish training-site distances must be finite and positive")
    scale = median(km for _, _, km in pairs)
    target = sites[target_dataset_id]
    target_coordinate = SiteCoordinate(target["latitude"], target["longitude"])
    provenance = {
        "rule": "median-positive-pairwise-outer-training-wgs84-km",
        "target_dataset_id": target_dataset_id,
        "target_site_id": target_site,
        "training_dataset_ids": train_ids,
        "training_site_ids": ordered_sites,
        "training_group_ids": [training[site]["group_id"] for site in ordered_sites],
        "pairwise_distances_km": [km for _, _, km in pairs],
        **(
            {"training_pairs": [[left, right] for left, right, _ in pairs]}
            if len(pairs) > 1
            else {}
        ),
    }
    predictions: list[dict[str, Any]] = []
    fit_rows: list[dict[str, Any]] = []
    for bin_id in roster["common_bins"]:
        coordinates = {
            item["group_id"]: locations[site] for site, item in training.items()
        }
        distances = {
            group: distance_km(coordinate, target_coordinate)
            for group, coordinate in coordinates.items()
        }
        fold = Fold(
            f"swedish-neotoma-site:{target_site}:bin:{bin_id}",
            tuple(f"neotoma-dataset:{dataset}" for dataset in train_ids),
            tuple(f"neotoma-dataset:{dataset}" for dataset in target_datasets),
            tuple(training[site]["group_id"] for site in ordered_sites),
            (target["group_id"],),
        )
        compositions = {}
        counts = {}
        for site in ordered_sites:
            item = training[site]
            group_counts = item["bins"][bin_id]
            total = sum(group_counts.values())
            counts[item["group_id"]] = group_counts
            compositions[item["group_id"]] = {
                taxon: group_counts[taxon] / total for taxon in taxa
            }
        values, bin_fits = _fit_prediction_bin(
            fold,
            compositions,
            counts,
            coordinates,
            distances,
            target_coordinate,
            target["group_id"],
            target_site,
            bin_id,
            train_ids,
            ordered_sites,
            scale,
            provenance,
        )
        fit_rows.extend(bin_fits)
        for method, fractions in values.items():
            predictions.append(
                {
                    "candidate_id": method,
                    "target_dataset_id": target_dataset_id,
                    "target_site_id": target_site,
                    "bin_id": int(bin_id),
                    "target_coordinate_used": target_coordinate.as_dict(),
                    "target_outcome_input": "target count profile was not opened by this prediction process",
                    "predicted_fractions": fractions,
                    "taxon_denominator": taxa,
                    "training_dataset_ids": train_ids,
                }
            )
    return {
        "schema_version": "swedish-direct-pollen-held-out-predictions.v3",
        "evidence_posture": "prior_exposed_development_not_confirmatory",
        "target_dataset_id": target_dataset_id,
        "target_site_id": target_site,
        "withheld_dataset_ids": list(target_datasets),
        "predictions": predictions,
        "fit_records": fit_rows,
    }


def _read_training_profile(
    workdir: Path, dataset: str, expected_sha256: str
) -> dict[str, Any]:
    body = read_regular_file(
        workdir / "prepared" / f"dataset-{dataset}.json", max_bytes=2_000_000
    )
    if hashlib.sha256(body).hexdigest() != expected_sha256:
        raise ValueError("Swedish training profile identity differs")
    profile = _json_unique(body)
    if not isinstance(profile, dict):
        raise ValueError("Swedish training profile is not a JSON object")
    return profile


def _read_frozen_manifest(workdir: Path, expected_sha256: str) -> dict[str, Any]:
    body = read_regular_file(workdir / "input-manifest.json", max_bytes=128_000)
    if hashlib.sha256(body).hexdigest() != expected_sha256:
        raise ValueError(
            "Swedish prediction input manifest differs from its preparation pin"
        )
    manifest = _json_unique(body)
    if not isinstance(manifest, dict):
        raise ValueError("Swedish preparation manifest is not a JSON object")
    return manifest


def _predict_owner_site(
    target_dataset_id: str,
    workdir: Path,
    config: dict[str, Any],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    """Publish one prediction while reading only captured training profiles."""
    roster_raw = read_regular_file(workdir / "owner-roster.json", max_bytes=2_000_000)
    config_raw = read_regular_file(workdir / "owner-config.json", max_bytes=128_000)
    if (
        manifest.get("owner_roster_sha256") != hashlib.sha256(roster_raw).hexdigest()
        or manifest.get("config_sha256") != hashlib.sha256(config_raw).hexdigest()
        or _json_unique(config_raw) != config
    ):
        raise ValueError("Swedish owner roster or configuration identity differs")
    _require_prepared_design(config, manifest, config_raw)
    roster = _json_unique(roster_raw)
    _require_owner_design(config, roster)
    _, _, assignments = held_out_site(roster, target_dataset_id)
    profiles = {}
    for dataset in sorted(
        dataset for values in assignments.values() for dataset in values
    ):
        profiles[dataset] = _read_training_profile(
            workdir, dataset, manifest["prepared_profile_sha256"][dataset]
        )
    payload = _owner_prediction_payload(target_dataset_id, config, roster, profiles)
    output_dir = workdir / "predictions"
    output_dir.mkdir(exist_ok=True)
    path = output_dir / f"dataset-{target_dataset_id}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(
        json.dumps(
            {
                "target_dataset_id": target_dataset_id,
                "prediction_file": str(path),
                "sha256": _sha(path),
                "predictions": len(payload["predictions"]),
            }
        )
    )
    return payload


def predict(
    target_dataset_id: str, workdir: Path, config_path: Path, *, manifest_sha256: str
) -> None:
    """Publish fixed-method predictions for one withheld Swedish dataset."""
    config_raw = read_regular_file(config_path, max_bytes=128_000)
    config = _json_unique(config_raw)
    if config.get("owner_roster_schema") == OWNER_ROSTER_SCHEMA:
        _predict_owner_site(
            target_dataset_id,
            workdir,
            config,
            _read_frozen_manifest(workdir, manifest_sha256),
        )
        return
    site_metadata = config["sites"]
    if target_dataset_id not in site_metadata:
        raise ValueError(f"unknown target dataset {target_dataset_id}")
    all_bins = {str(value) for value in config["common_age_bin_ids"]}
    taxa = tuple(config["closed_taxa"])
    if (
        not taxa
        or any(not isinstance(taxon, str) for taxon in taxa)
        or list(taxa) != sorted(set(taxa))
    ):
        raise ValueError("Swedish declared taxa must be unique and in canonical order")
    manifest = _read_frozen_manifest(workdir, manifest_sha256)
    _require_prepared_design(config, manifest, config_raw)
    target = manifest["source_site_metadata"][target_dataset_id]
    target_group = target["group_id"]
    train_ids = sorted(key for key in site_metadata if key != target_dataset_id)
    train = {
        key: _read_training_profile(
            workdir, key, manifest["prepared_profile_sha256"][key]
        )
        for key in train_ids
    }
    scale, scale_provenance = _training_scale(config, target_dataset_id, train)
    predictions: list[dict[str, Any]] = []
    fit_rows: list[dict[str, Any]] = []
    for bin_id in sorted(all_bins, key=int):
        bin_profiles = {key: value["bins"][bin_id] for key, value in train.items()}
        compositions = {
            profile["group_id"]: {
                taxon: count / sum(bin_profiles[key]["counts"].values())
                for taxon, count in bin_profiles[key]["counts"].items()
            }
            for key, profile in train.items()
        }
        coordinates = {
            profile["group_id"]: SiteCoordinate(
                profile["latitude"], profile["longitude"]
            )
            for key, profile in train.items()
        }
        target_coordinate = SiteCoordinate(target["latitude"], target["longitude"])
        distances = {
            profile["group_id"]: distance_km(
                coordinates[profile["group_id"]], target_coordinate
            )
            for key, profile in train.items()
        }
        fold = Fold(
            f"swedish-neotoma-site:{target['site_id']}:bin:{bin_id}",
            tuple(profile["record_id"] for profile in train.values()),
            (target["record_id"],),
            tuple(profile["group_id"] for profile in train.values()),
            (target_group,),
        )
        fold_predictions, bin_fits = _fit_prediction_bin(
            fold,
            compositions,
            {train[key]["group_id"]: bin_profiles[key]["counts"] for key in train_ids},
            coordinates,
            distances,
            target_coordinate,
            target_group,
            target["site_id"],
            bin_id,
            train_ids,
            [train[key]["site_id"] for key in train_ids],
            scale,
            scale_provenance,
        )
        fit_rows.extend(bin_fits)
        for method, fractions in fold_predictions.items():
            predictions.append(
                {
                    "candidate_id": method,
                    "target_dataset_id": target_dataset_id,
                    "target_site_id": target["site_id"],
                    "bin_id": int(bin_id),
                    "target_coordinate_used": target_coordinate.as_dict(),
                    "target_outcome_input": "target count profile was not opened by this prediction process",
                    "predicted_fractions": fractions,
                    "taxon_denominator": taxa,
                    "training_dataset_ids": train_ids,
                }
            )
    output_dir = workdir / "predictions"
    output_dir.mkdir(exist_ok=True)
    path = output_dir / f"site-{target['site_id']}.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": "swedish-direct-pollen-held-out-predictions.v2",
                "evidence_posture": "prior_exposed_development_not_confirmatory",
                "target_dataset_id": target_dataset_id,
                "target_site_id": target["site_id"],
                "predictions": predictions,
                "fit_records": fit_rows,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "target_dataset_id": target_dataset_id,
                "prediction_file": str(path),
                "sha256": _sha(path),
                "predictions": len(predictions),
            }
        )
    )


def _summarize_scores(
    score_rows: list[dict[str, Any]],
    targets: dict[str, str],
    bins: set[int],
    *,
    allow_shared_owner: bool = False,
) -> dict[str, dict[str, Any]]:
    """Aggregate each complete method/bin roster by admitted site ID."""
    owners = list(targets.values())
    if (
        not targets
        or any(not owner for owner in owners)
        or (not allow_shared_owner and len(owners) != len(set(owners)))
    ):
        raise ValueError("Swedish target site IDs differ")
    expected = {
        (method, dataset, bin_id)
        for method in METHODS
        for dataset in targets
        for bin_id in bins
    }
    observed = [
        (row["candidate_id"], row["target_dataset_id"], row["bin_id"])
        for row in score_rows
    ]
    if not bins or len(observed) != len(expected) or set(observed) != expected:
        raise ValueError("Swedish score owner/bin roster differs")
    if any(
        row["target_site_id"] != targets[row["target_dataset_id"]]
        or row["status"] != "scored"
        for row in score_rows
    ):
        raise ValueError("Swedish score owner or status differs")
    candidate_stats: dict[str, dict[str, Any]] = {}
    for method in METHODS:
        rows = sorted(
            (row for row in score_rows if row["candidate_id"] == method),
            key=lambda row: (row["target_dataset_id"], row["bin_id"]),
        )
        by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            by_site[row["target_site_id"]].append(row)
        site_macro = {
            site_id: {
                "site_labels": sorted({row["target_site"] for row in site_rows}),
                "dataset_ids": sorted({row["target_dataset_id"] for row in site_rows}),
                "site_macro_mae_fraction": sum(row["mae_fraction"] for row in site_rows)
                / len(site_rows),
                "site_macro_hellinger": sum(
                    row["hellinger_distance"] for row in site_rows
                )
                / len(site_rows),
                "scored_bins": len(bins) if allow_shared_owner else len(site_rows),
                **(
                    {"scored_dataset_bins": len(site_rows)}
                    if allow_shared_owner
                    else {}
                ),
            }
            for site_id, site_rows in by_site.items()
        }
        candidate_stats[method] = {
            "site_grouping_schema": "neotoma-site-id.v2"
            if allow_shared_owner
            else "neotoma-site-id.v1",
            **(
                {
                    "physical_sites": len(site_macro),
                    "site_bins": len(site_macro) * len(bins),
                }
                if allow_shared_owner
                else {}
            ),
            "attempted": len(rows),
            "scored": len(rows),
            "site_macro_mae_fraction": sum(
                x["site_macro_mae_fraction"] for x in site_macro.values()
            )
            / len(site_macro),
            "site_macro_hellinger": sum(
                x["site_macro_hellinger"] for x in site_macro.values()
            )
            / len(site_macro),
            "per_site": site_macro,
        }
    return candidate_stats


@dataclass(frozen=True)
class ScoreInputPins:
    """Independent stage identities from an admitted preparation and prediction."""

    manifest: str
    prepared: dict[str, str]
    predictions: dict[str, str]


def _scoring_design(
    workdir: Path,
    repository: Path,
    manifest_sha256: str | None,
    config_path: Path | None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    manifest_path = workdir / "input-manifest.json"
    manifest_raw = (
        read_regular_file(manifest_path, max_bytes=128_000)
        if manifest_path.exists() or manifest_path.is_symlink()
        else b"{}"
    )
    if (
        manifest_sha256 is not None
        and hashlib.sha256(manifest_raw).hexdigest() != manifest_sha256
    ):
        raise ValueError("Swedish score input manifest differs from its stage pin")
    manifest = _json_unique(manifest_raw)
    owner_mode = "owner_roster_sha256" in manifest
    roster = None
    if owner_mode:
        if manifest_sha256 is None:
            raise ValueError("Swedish owner score needs an independent preparation pin")
        roster_raw = read_regular_file(
            workdir / "owner-roster.json", max_bytes=2_000_000
        )
        config_raw = read_regular_file(workdir / "owner-config.json", max_bytes=128_000)
        if (
            hashlib.sha256(roster_raw).hexdigest() != manifest["owner_roster_sha256"]
            or hashlib.sha256(config_raw).hexdigest() != manifest["config_sha256"]
        ):
            raise ValueError("Swedish owner roster or configuration identity differs")
        roster = _json_unique(roster_raw)
        config = _json_unique(config_raw)
    else:
        config_raw = read_regular_file(
            config_path
            or repository
            / "docs/report/pollen-reconstruction/swedish-direct-pollen/config.json",
            max_bytes=128_000,
        )
        config = _json_unique(config_raw)
    if (
        manifest
        and manifest.get("config_sha256") != hashlib.sha256(config_raw).hexdigest()
    ):
        raise ValueError("Swedish score configuration differs from preparation")
    if "source_site_metadata" in manifest or owner_mode:
        _require_prepared_design(config, manifest, config_raw)
    if roster is not None:
        _require_owner_design(config, roster)
    return config, manifest, roster


def _scoring_inputs(
    workdir: Path,
    repository: Path,
    pins: ScoreInputPins | None,
    config: dict[str, Any],
    manifest: dict[str, Any],
    roster: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    datasets = config["sites"] if roster is not None else DATASETS
    profiles = {}
    for dataset in datasets:
        raw = read_regular_file(
            workdir / "prepared" / f"dataset-{dataset}.json", max_bytes=2_000_000
        )
        digest = hashlib.sha256(raw).hexdigest()
        if (pins is not None and digest != pins.prepared[dataset]) or (
            roster is not None
            and digest != manifest["prepared_profile_sha256"].get(dataset)
        ):
            raise ValueError("Swedish prepared profile identity differs")
        profiles[dataset] = _json_unique(raw)
    if "source_sample_roster" in manifest:
        validate_source_sample_roster(manifest["source_sample_roster"], profiles)
    if pins is None:
        native = _prepare_profiles(
            repository / "data/neotoma/raw/neotoma_pollen_dataset_downloads", config
        )
        if manifest and (
            manifest.get("source_files") != native.source_hashes
            or (
                "source_site_metadata" in manifest
                and manifest["source_site_metadata"] != native.site_metadata
            )
            or (
                "source_sample_roster" in manifest
                and manifest["source_sample_roster"] != native.sample_roster
            )
        ):
            raise ValueError("Swedish score source edition or site metadata differs")
        for dataset, profile in profiles.items():
            # The display label is not a native identity or a scoring input.
            expected = {**native.profiles[dataset], "site": profile.get("site")}
            if json.dumps(profile, sort_keys=True) != json.dumps(
                expected, sort_keys=True
            ):
                raise ValueError(
                    "Swedish prepared outcome differs from the native sample census"
                )
    if (
        roster is not None
        and owner_roster(
            profiles, {str(bin_id) for bin_id in config["common_age_bin_ids"]}
        )
        != roster
    ):
        raise ValueError(
            "Swedish prepared samples differ from the physical-site roster"
        )
    return profiles


def score(
    workdir: Path,
    *,
    repository: Path | None = None,
    pins: ScoreInputPins | None = None,
    config_path: Path | None = None,
    manifest_sha256: str | None = None,
) -> None:
    """Score captured predictions on independently admitted Swedish observations."""
    repository = repository or Path(__file__).resolve().parents[5]
    if config_path is not None and pins is None:
        raise ValueError(
            "An alternate Swedish score design needs independent stage pins"
        )
    if pins is not None:
        if manifest_sha256 is not None and manifest_sha256 != pins.manifest:
            raise ValueError("Swedish score preparation pins differ")
        manifest_sha256 = pins.manifest
    config, manifest, roster = _scoring_design(
        workdir, repository, manifest_sha256, config_path
    )
    owner_mode = roster is not None
    if pins is not None and set(pins.prepared) != set(config["sites"]):
        raise ValueError("Swedish score stage owner census differs")
    target_sites = {
        dataset: site["site_id"]
        for dataset, site in (config["sites"] if owner_mode else DATASETS).items()
    }
    predictions = frozen_predictions(
        lambda name: read_regular_file(
            workdir / "predictions" / name, max_bytes=2_000_000
        ),
        config,
        owner_mode,
        target_sites,
        METHODS,
        pins.predictions if pins is not None else None,
    )
    profiles = _scoring_inputs(workdir, repository, pins, config, manifest, roster)
    common_bins = {str(bin_id) for bin_id in config["common_age_bin_ids"]}
    taxa = config["closed_taxa"]
    if any(
        not common_bins.issubset(profile["bins"])
        or any(
            sorted(profile["bins"][bin_id]["counts"]) != taxa for bin_id in common_bins
        )
        for profile in profiles.values()
    ):
        raise ValueError("Swedish prepared bin or taxon denominator differs")
    score_rows: list[dict[str, Any]] = []
    prediction_rows: list[dict[str, Any]] = []
    for dataset_id, profile in profiles.items():
        _design_site(config["sites"][dataset_id], profile, dataset_id)
        saved, prediction_digest = predictions[dataset_id]
        if roster is not None:
            training = {
                dataset: observation
                for dataset, observation in profiles.items()
                if observation["site_id"] != profile["site_id"]
            }
            reconstructed = json.loads(
                json.dumps(
                    _owner_prediction_payload(dataset_id, config, roster, training)
                )
            )
            reconstructed["predictions"] = ordered_fold_rows(
                reconstructed["predictions"],
                "candidate_id",
                {int(bin_id) for bin_id in common_bins},
                METHODS,
            )
            reconstructed["fit_records"] = ordered_fold_rows(
                reconstructed["fit_records"],
                "method",
                {int(bin_id) for bin_id in common_bins},
                METHODS,
            )
            if reconstructed != saved:
                raise ValueError(
                    "Swedish owner-site prediction differs from its training sources"
                )
        else:
            _validate_saved_fitted_predictions(saved, profiles, dataset_id)
            _validate_saved_baseline_predictions(saved, profiles, dataset_id)
        for prediction in saved["predictions"]:
            counts = profile["bins"][str(prediction["bin_id"])]["counts"]
            observed_bin = profile["bins"][str(prediction["bin_id"])]
            total = sum(counts.values())
            if (
                any(type(count) is not int or count < 0 for count in counts.values())
                or not 0 < total <= 2**53
                or type(observed_bin.get("closed_nisp_count")) is not int
                or observed_bin["closed_nisp_count"] != total
                or type(observed_bin.get("all_nisp_count")) is not int
                or observed_bin["all_nisp_count"] < total
                or type(observed_bin.get("sample_count")) is not int
                or observed_bin["sample_count"] <= 0
            ):
                raise ValueError("Swedish observed count or effort denominator differs")
            observed = {taxon: count / total for taxon, count in counts.items()}
            fractions = prediction["predicted_fractions"]
            scored = score_pollen(fractions, counts)
            hellinger = hellinger_distance(fractions, observed)
            score_rows.append(
                {
                    "candidate_id": prediction["candidate_id"],
                    "target_dataset_id": dataset_id,
                    "target_site_id": profile["site_id"],
                    "target_site": profile["site"],
                    "bin_id": prediction["bin_id"],
                    "bin_lower_cal_bp": prediction["bin_id"] * AGE_WIDTH,
                    "bin_upper_cal_bp_exclusive": (prediction["bin_id"] + 1)
                    * AGE_WIDTH,
                    "target_sample_count": profile["bins"][str(prediction["bin_id"])][
                        "sample_count"
                    ],
                    "target_closed_nisp_count": total,
                    "target_all_nisp_count": profile["bins"][str(prediction["bin_id"])][
                        "all_nisp_count"
                    ],
                    "target_excluded_nisp_count": profile["bins"][
                        str(prediction["bin_id"])
                    ]["all_nisp_count"]
                    - total,
                    "status": scored.status,
                    "mae_fraction": scored.mae_fraction,
                    "hellinger_distance": hellinger,
                    "training_dataset_ids": ";".join(
                        prediction["training_dataset_ids"]
                    ),
                    "prediction_sha256": prediction_digest,
                }
            )
            for taxon in prediction["taxon_denominator"]:
                prediction_rows.append(
                    {
                        "candidate_id": prediction["candidate_id"],
                        "target_dataset_id": dataset_id,
                        "target_site_id": profile["site_id"],
                        "bin_id": prediction["bin_id"],
                        "taxon": taxon,
                        "observed_count": counts[taxon],
                        "predicted_fraction": fractions[taxon],
                        "target_outcome_opened_after_saved_prediction": True,
                    }
                )
    _write_csv(workdir / "scores.csv", list(score_rows[0]), score_rows)
    _write_csv(
        workdir / "predictions-scored.csv", list(prediction_rows[0]), prediction_rows
    )
    candidate_stats = _summarize_scores(
        score_rows,
        {dataset: profile["site_id"] for dataset, profile in profiles.items()},
        {int(bin_id) for bin_id in common_bins},
        allow_shared_owner=owner_mode,
    )
    (workdir / "summary.json").write_text(
        json.dumps(candidate_stats, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        "# Swedish Neotoma direct-pollen prediction",
        "",
        "This is a prior-exposed exploratory whole-site-held-out prediction of a declared 16-taxon exact-name pollen subcomposition. It is a statistical observed-pollen comparison, not REVEALS/LOVE, an LRA result, a vegetation-accuracy estimate, or a confirmatory test.",
        "",
        "The three independent Neotoma site IDs are held out one at a time. At each of 13 shared 500 calibrated-BP bins, the target coordinate is allowed and its pollen counts are omitted from that fold's prediction job. The prediction file is saved and hashed before the separate scoring job opens its target count profile. The fixed candidates are training mean, nearest site, inverse-distance-squared, and the existing CLR/WGS84 RBF-ridge with half-count replacement on training cells only, median positive training distance and ridge 0.01. No candidate selection uses these outcomes.",
        "",
        "Missing Neotoma NISP rows are interpreted as zero cells in the count matrix following the [documented Neotoma workflow](https://open.neotomadb.org/Current_Workshop/simple_workflow.html), which uses `pivot_wider(..., values_fill = 0)` for count matrices. The response is closed over the 16 exact taxon labels present in all three native inventories, without a taxon crosswalk. Those taxa contain 45–57% of each site's recorded NISP; all excluded labels/counts are enumerated in `exclusions.csv`. Scores apply only to this subcomposition.",
        "",
        "All four candidates cover the same 39 held-out site-bin targets. Site-macro scores average bins within each lake and then weight the three lakes equally. With three sites, aggregate uncertainty/generalization claims are limited. The two southern sites are close to each other while Abborrtjärnen is much farther north; this is an extremely small and geographically unbalanced test.",
        "",
        "| Candidate | Attempted | Scored | Site-macro MAE (fraction) | Site-macro Hellinger |",
        "|---|---:|---:|---:|---:|",
    ]
    if config_path is not None and not owner_mode:
        lines[4] = (
            f"The three independent Neotoma site IDs are held out one at a time across "
            f"{len(common_bins)} declared 500 calibrated-BP bins. Each fold uses source "
            "coordinates and training pollen only. The four fixed candidates use the same "
            "outer-training and preprocessing rules as the point comparison."
        )
        lines[8] = (
            f"All four candidates cover the same {len(profiles) * len(common_bins)} "
            "held-out site-bin targets. Site-macro scores weight the three lakes equally."
        )
    if owner_mode:
        owner_ids = [profile["site_id"] for profile in profiles.values()]
        lines[2] = (
            f"This is a prior-exposed exploratory physical-site-held-out comparison on a declared {len(taxa)}-taxon observed-pollen subcomposition. It is not an LRA result, vegetation-accuracy estimate or confirmatory test."
        )
        lines[4] = (
            "Every dataset of the target physical site is withheld from its prediction. Within each training site and bin, counts are pooled only after native sample and analysis-unit identities have been checked for overlap. The fixed methods use training mean, nearest site, inverse-distance-squared and CLR/WGS84 RBF-ridge with a training-site distance scale. The target coordinate is allowed; target counts are not prediction inputs."
        )
        lines[6] = (
            "Scores use the declared exact-name taxon subcomposition and the stated zero-cell interpretation in the input manifest. Distinct native sample and analysis-unit IDs do not establish physical independence of sediment material."
        )
        lines[8] = (
            f"Each method covers {len(profiles)} datasets across {len(set(owner_ids))} physical sites and {len(common_bins)} common bins. Dataset-bin scores are averaged within each site, then sites receive equal weight. These are descriptive observed-pollen comparisons."
        )
    for method, metrics in candidate_stats.items():
        lines.append(
            f"| {method} | {metrics['attempted']} | {metrics['scored']} | {metrics['site_macro_mae_fraction']:.6f} | {metrics['site_macro_hellinger']:.6f} |"
        )
    lines.extend(
        [
            "",
            "## Source and readiness",
            "",
            "The [EPD policy](https://epdweblog.org/epd_data_home/epd_policy/) states that EPD data available through Neotoma may be reused under CC BY 4.0 with Neotoma, EPD, and original investigator attribution. Dataset DOIs and contributor names are retained in `cohort.csv`. The direct-pollen channel is eligible under that rule. Separate LRA readiness remains false because source-backed basin geometry/radius, PPE, fall speeds and dispersal choices have not been admitted. No vegetation reference was opened or used.",
            "",
            "Native ages are sample-owned calibrated radiocarbon years BP under one Neotoma chronology ID per dataset; sample older/younger uncertainty bounds are null. Fixed 500-year bins are an exploratory aggregation choice. The existing question bundle remains relevant to Rootsi workbook age labels, rights and workbook-to-Neotoma relationships; it does not block this Neotoma-only prediction.",
            "",
            "## Reproduction",
            "",
            "Run `prepare`, then one `predict --target-dataset-id ID` for each of `19913`, `53995`, and `54001`, then `score`; see `config.json` and the managed job plans beside this result. The source files and configuration hashes are recorded in `input-manifest.json`.",
        ]
    )
    if owner_mode:
        lines[-1] = (
            "Run `prepare` and save its printed `input_manifest_sha256`. "
            "Pass it as `--expected-manifest-sha256` to each "
            "`predict --target-dataset-id ID` call and to `score`. "
            "The preparation manifest binds the source, configuration and "
            "metadata-only owner roster."
        )
    (workdir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "summary": candidate_stats,
                "scored_rows": len(score_rows),
                "prediction_rows": len(prediction_rows),
            },
            indent=2,
        )
    )


def main() -> None:
    """Run the CLI to prepare and run a grouped direct-pollen prediction on three EPD datasets."""
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--data-root", type=Path, required=True)
    prepare_parser.add_argument("--workdir", type=Path, required=True)
    prepare_parser.add_argument("--config", type=Path, required=True)
    predict_parser = commands.add_parser("predict")
    predict_parser.add_argument("--target-dataset-id", required=True)
    predict_parser.add_argument("--workdir", type=Path, required=True)
    predict_parser.add_argument("--config", type=Path, required=True)
    predict_parser.add_argument("--expected-manifest-sha256", required=True)
    score_parser = commands.add_parser("score")
    score_parser.add_argument("--workdir", type=Path, required=True)
    score_parser.add_argument(
        "--expected-manifest-sha256",
        help="Use the digest printed by prepare for physical-site scoring.",
    )
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.data_root, args.workdir, args.config)
    elif args.command == "predict":
        predict(
            args.target_dataset_id,
            args.workdir,
            args.config,
            manifest_sha256=args.expected_manifest_sha256,
        )
    else:
        score(args.workdir, manifest_sha256=args.expected_manifest_sha256)


if __name__ == "__main__":
    main()
