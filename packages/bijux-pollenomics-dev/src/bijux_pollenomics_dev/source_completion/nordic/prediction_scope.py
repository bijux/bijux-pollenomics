"""Bind Nordic prediction outcomes and witnesses to prepared native operands."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
from typing import Any, Literal

from bijux_pollenomics.analysis.lra_validation.baselines import predict_spatial_baseline
from bijux_pollenomics.analysis.lra_validation.contracts import Fold
from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics.core.filesystem import read_regular_file

from .represented_mixture import require_closed_vector

BASELINE_METHODS: tuple[
    Literal["training_mean"],
    Literal["nearest_site"],
    Literal["inverse_distance_squared"],
] = ("training_mean", "nearest_site", "inverse_distance_squared")
METHODS = BASELINE_METHODS + ("clr_rbf_ridge",)
COUNTRIES = ("DK", "FI", "NO")
CURRENT_ORIGIN = "captured_current_execution"
HISTORICAL_ORIGIN = "frozen_historical_predictions"
SUPPLIED_ORIGIN = "validated_supplied_predictions"
NO_POSITIVE_DISTANCE = "no_positive_target_to_training_distance"
TAXA = (
    "Alnus",
    "Amaranthaceae",
    "Betula",
    "Cichorioideae",
    "Cyperaceae",
    "Filipendula",
    "Frangula alnus",
    "Nuphar",
    "Plantago lanceolata",
    "Plantago media",
    "Populus",
    "Quercus",
    "Rosaceae undiff.",
    "Salix",
    "Thalictrum",
    "Ulmus",
)

PREPARED_FILES = (
    "target-metadata.json",
    *(
        f"inputs/{kind}-{country}.json"
        for country in COUNTRIES
        for kind in ("metadata", "training")
    ),
)


def prepared_input(
    workdir: Path, manifest: Mapping[str, Any], name: str
) -> dict[str, Any]:
    """Verify prepared operands against the separately frozen request."""
    pins = manifest.get("prepared_file_sha256")
    if (
        name not in PREPARED_FILES
        or not isinstance(pins, dict)
        or manifest.get("declared_prediction_methods") != list(METHODS)
        or set(pins) != set(PREPARED_FILES)
    ):
        raise ValueError("Nordic declared prediction request is missing or differs")
    content = read_regular_file(workdir / name, max_bytes=128 * 1024 * 1024)
    if sha256(content).hexdigest() != pins[name]:
        raise ValueError(f"Nordic prepared prediction input digest differs: {name}")
    document = json.loads(content)
    if not isinstance(document, dict):
        raise ValueError(f"Nordic prepared prediction input is not an object: {name}")
    return document


def coordinate(payload: Mapping[str, float]) -> SiteCoordinate:
    """Decode the prepared WGS84 coordinate consistently in both consumers."""
    return SiteCoordinate(
        latitude=float(payload["latitude"]), longitude=float(payload["longitude"])
    )


def fold_identity(country: str, site: str, bin_id: int) -> str:
    """Identify a planned fold even when it cannot produce an estimate."""
    return f"country-held-out:{country}:site:{site}:bin:{bin_id}"


def target_roster(
    metadata: Mapping[str, Any], country: str
) -> dict[tuple[str, int], dict[str, Any]]:
    """Obtain required targets from the request before reading any predictions."""
    if metadata.get("country") != country:
        raise ValueError("Nordic target country differs from prepared request")
    targets: dict[tuple[str, int], dict[str, Any]] = {}
    seen_sites: set[str] = set()
    for site in metadata["sites"]:
        site_id = site["site_id"]
        if not isinstance(site_id, str) or not site_id or site_id in seen_sites:
            raise ValueError("Nordic prepared target site identity differs")
        seen_sites.add(site_id)
        for bin_id in site["candidate_bin_ids"]:
            if (
                not isinstance(bin_id, str)
                or not bin_id.isascii()
                or not bin_id.isdecimal()
                or str(int(bin_id)) != bin_id
            ):
                raise ValueError("Nordic prepared target bin identity differs")
            key = (site_id, int(bin_id))
            if key in targets:
                raise ValueError("Nordic prepared target bin is duplicated")
            targets[key] = site
    return targets


def baseline_predictions(
    fold: Fold,
    distances: Mapping[str, float],
    profiles: Mapping[str, Any],
    bin_id: str,
) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, Any]]]:
    """Execute the exact named baseline methods and record their native owners."""
    native = {p["group_id"]: p for p in profiles.values()}
    compositions = {
        group: {
            taxon: count / profile["bins"][bin_id]["closed_nisp"]
            for taxon, count in profile["bins"][bin_id]["counts"].items()
        }
        for group, profile in native.items()
    }
    for composition in compositions.values():
        require_closed_vector(composition, TAXA)
    predictions: dict[str, dict[str, float]] = {}
    evidence: dict[str, dict[str, Any]] = {}
    for method in BASELINE_METHODS:
        estimate = predict_spatial_baseline(
            fold,
            compositions,
            method=method,
            input_ids=fold.train_record_ids,
            dependency_graph=dict.fromkeys(fold.train_record_ids, ()),
            distances_km=distances if method != "training_mean" else None,
            predictor_group_ids=fold.train_group_ids,
            reduction_profile="left-fold-binary64-v1",
        )
        predictions[method] = dict(estimate.fractions)
        donors = dict(estimate.selected_compositions)
        if estimate.weight_sum is None:
            raise ValueError("Nordic baseline contributor denominator is missing")
        evidence[method] = {
            "reduction_profile": "left-fold-binary64-v1",
            "training_manifest_sha256": estimate.training_manifest_sha256,
            "weight_sum": estimate.weight_sum,
            "distance_used_in_prediction": method != "training_mean",
            "represented_nonzero_group_ids": [
                group for group, weight in estimate.selected_weights if weight > 0
            ],
            "underflowed_group_ids": [
                group for group, weight in estimate.selected_weights if weight == 0
            ],
            "contributors": [
                {
                    "group_id": group,
                    "site_id": native[group]["site_id"],
                    "record_id": native[group]["record_id"],
                    "distance_km": distances[group],
                    "unnormalized_weight": weight,
                    "closed_composition": dict(donors[group]),
                }
                for group, weight in estimate.selected_weights
            ],
        }
    return predictions, evidence


def _donor_distance(donor: SiteCoordinate, target: SiteCoordinate) -> float:
    # Exact WGS84 endpoint equivalence is independent of PROJ's rounding.
    if donor.latitude == target.latitude and (
        donor.longitude == target.longitude
        or abs(target.latitude) == 90
        or abs(donor.longitude) == abs(target.longitude) == 180
    ):
        return 0.0
    distance = distance_km(donor, target)
    if not math.isfinite(distance) or distance <= 0:
        raise ValueError(
            "Distinct Nordic coordinates require a finite positive distance"
        )
    return distance


@dataclass(frozen=True)
class PredictionSupport:
    """The represented site support for one complete country prediction fold."""

    fold: Fold | None
    distances: dict[str, float]
    training_groups: list[str]
    ridge_scale_km: float | None
    refusal: str | None


def target_fold(
    country: str,
    target: Mapping[str, Any],
    bin_id: str,
    profiles: Mapping[str, Any],
) -> PredictionSupport:
    """Bind the joint fold, its positive scale and its refusal to physical groups."""
    records = tuple(p["record_id"] for _, p in sorted(profiles.items()))
    groups = tuple(p["group_id"] for _, p in sorted(profiles.items()))
    eligible = sorted(set(groups))
    if len(eligible) != len(groups) or len(set(records)) != len(records):
        raise ValueError("Nordic prepared training owners are duplicated")
    if any(p["country"] == country for p in profiles.values()):
        raise ValueError("Nordic held-out country appears in the training owners")
    if len(eligible) < 2:
        return PredictionSupport(
            None,
            {},
            eligible,
            None,
            "fewer_than_two_training_site_groups_with_positive_closed_counts",
        )
    target_center = coordinate(target["coordinate"])
    distances = {
        p["group_id"]: _donor_distance(coordinate(p["coordinate"]), target_center)
        for p in profiles.values()
    }
    positive = [distance for distance in distances.values() if distance > 0]
    if not positive:
        return PredictionSupport(None, distances, eligible, None, NO_POSITIVE_DISTANCE)
    fold = Fold(
        fold_identity(country, target["site_id"], int(bin_id)),
        records,
        (f"neotoma-site:{target['site_id']}:bin:{bin_id}",),
        groups,
        (target["group_id"],),
    )
    return PredictionSupport(fold, distances, eligible, median(positive), None)


def profiles_for_bin(profiles: Mapping[str, Any], bin_id: str) -> dict[str, Any]:
    """Select prepared count-bearing profiles on the declared temporal bin."""
    return {
        key: p
        for key, p in profiles.items()
        if bin_id in p["bins"] and p["bins"][bin_id]["closed_nisp"] > 0
    }


def validate_country_predictions(
    payload: Mapping[str, Any],
    country: str,
    metadata: Mapping[str, Any],
    profiles: Mapping[str, Any],
) -> None:
    """Check all declared methods, refusals and captured native contributors."""
    targets = target_roster(metadata, country)
    if (
        payload.get("schema_version") != "nordic-direct-pollen-country-held-out.v1"
        or payload.get("country") != country
        or not isinstance(payload.get("predictions"), list)
        or not isinstance(payload.get("refused_targets"), list)
    ):
        raise ValueError("Nordic country prediction envelope differs")
    rows: dict[tuple[str, int, str], dict[str, Any]] = {}
    for row in payload["predictions"]:
        key = (row["target_site_id"], row["bin_id"], row["method"])
        if (
            key[:2] not in targets
            or type(key[1]) is not int
            or key[2] not in METHODS
            or key in rows
        ):
            raise ValueError(
                f"Nordic prediction key is duplicated or undeclared: {key}"
            )
        rows[key] = row
    refused: dict[tuple[str, int], dict[str, Any]] = {}
    for row in payload["refused_targets"]:
        refusal_key = (row["site_id"], row["bin_id"])
        if (
            refusal_key not in targets
            or type(refusal_key[1]) is not int
            or refusal_key in refused
        ):
            raise ValueError(
                f"Nordic target refusal is duplicated or undeclared: {refusal_key}"
            )
        refused[refusal_key] = row
    profile_bins = {
        b: profiles_for_bin(profiles, str(b)) for b in {b for _, b in targets}
    }
    for (site, bin_id), target in targets.items():
        support = target_fold(country, target, str(bin_id), profile_bins[bin_id])
        fold = support.fold
        methods = {method: rows.get((site, bin_id, method)) for method in METHODS}
        refusal = refused.get((site, bin_id))
        if fold is None:
            if (
                any(row is not None for row in methods.values())
                or refusal is None
                or refusal.get("country") != country
                or refusal.get("fold_id") != fold_identity(country, site, bin_id)
                or refusal.get("reason") != support.refusal
                or refusal.get("training_groups") != support.training_groups
                or refusal.get("refused_methods") != list(METHODS)
            ):
                raise ValueError(
                    f"Nordic required target refusal differs: {(country, site, bin_id)}"
                )
            continue
        if refusal is not None or any(row is None for row in methods.values()):
            raise ValueError(
                f"Nordic declared prediction methods are missing or incorrectly refused: {(country, site, bin_id)}"
            )
        estimates, witnesses = baseline_predictions(
            fold, support.distances, profile_bins[bin_id], str(bin_id)
        )
        training_sites = sorted(p["site_id"] for p in profile_bins[bin_id].values())
        for method, row in methods.items():
            assert row is not None
            if (
                row.get("country") != country
                or row.get("fold_id") != fold.fold_id
                or row.get("target_site_name") != target["site_name"]
                or row.get("target_coordinate_input") != target["coordinate"]
                or row.get("taxon_axis") != list(TAXA)
                or row.get("training_group_ids") != support.training_groups
                or row.get("training_site_ids") != training_sites
                or row.get("target_pollen_counts_read") is not False
            ):
                raise ValueError(
                    f"Nordic prediction source owner, fold or axis differs: {(country, site, bin_id, method)}"
                )
            require_closed_vector(row.get("prediction_fractions"), TAXA)
            if method in BASELINE_METHODS:
                if (
                    row.get("baseline_contributors") != witnesses[method]
                    or row["prediction_fractions"] != estimates[method]
                ):
                    raise ValueError(
                        f"Nordic native contributor witness or output differs: {(country, site, bin_id, method)}"
                    )
            elif "baseline_contributors" in row:
                raise ValueError(
                    "Nordic ridge output cannot carry a baseline mixture witness"
                )
