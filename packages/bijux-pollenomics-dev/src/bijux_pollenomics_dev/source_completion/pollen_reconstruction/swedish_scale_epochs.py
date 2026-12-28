"""Reopen Swedish point and interval score epochs on their exact count support."""

from __future__ import annotations

from collections.abc import Mapping
import csv
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from math import exp, isclose, log
from pathlib import Path
from statistics import mean, median
from typing import Any

from bijux_pollenomics.analysis.lra_validation.metrics import (
    hellinger_distance,
    score_pollen,
)
from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as study

from .swedish_scale import FAMILY, SCALE_TOLERANCE_KM, compare

POINT = FAMILY / "swedish-direct-pollen"
INTERVAL = FAMILY / "age-interval-sensitivity"
HISTORICAL = "archived_target_median"
CURRENT = "current_training_pair"
SCORE_TOLERANCE = 1e-12
ARCHIVED_INTERVAL_ACTOR = Path(
    "data/source-custody/swedish-prediction-scales/interval-replay.py"
)
ARCHIVED_SHA256 = {
    "swedish-direct-pollen/cohort.csv": "f37cd64cfe3799a92d5492a558e58b4ce81888e25dcf53025ca94df301e65349",
    "swedish-direct-pollen/exclusions.csv": "f12714ca2532842a5248d86f27efcc0ea8f48d736ce7b2f4aee243590b78f26e",
    "swedish-direct-pollen/input-manifest.json": "7fd3e2a94aecbc99c23df84f888368cf23dba42121eba92b1c4eb582ae4a991f",
    "swedish-direct-pollen/config.json": "9e330aec087180acb11638f544e773f53b6ffc1444da4e4d9840e53ad1849fd0",
    "swedish-direct-pollen/scores.csv": "3ac45ac3f764ce3784b0d6afb36fe5217d56d8670cbab19a3bb9e6df8ada439b",
    "swedish-direct-pollen/summary.json": "a42c2feaf536cd3ef026c84a650e37080574afd406073d49e8c70f545688a64e",
    "swedish-direct-pollen/predictions-scored.csv": "b5d10daa3884e21981625b037c23b4357c58af09892bdd42ee34ac6b2f4b5665",
    "swedish-direct-pollen/prepared/dataset-19913.json": "fad881f64fae9fcf632854068274375f4f842398cfe2255ba71b68e9a6335d79",
    "swedish-direct-pollen/prepared/dataset-53995.json": "7ff0ce9286983ab726e6fb9bcd95df3cf393ef0df7efde81a79b78d2c3fd92e5",
    "swedish-direct-pollen/prepared/dataset-54001.json": "3231eb8ca83f99b3ecdeca8eb8aacc7f60c4bbf2547dca2c0e2c23a98e98b520",
    "swedish-direct-pollen/predictions/site-13338.json": "d4ac566aec99afe1351e267b7736dc059b92580388bd340b9df5cfa961e6da9a",
    "swedish-direct-pollen/predictions/site-28869.json": "58c8396d849c4b2275b111a35c7605b61c8cc0456bbbe870e8d3cf6713a7e52d",
    "swedish-direct-pollen/predictions/site-28872.json": "89eb64b226c67b86a07e15f34d97b78a42f4849140f5831ca3b0fa6263cb0926",
    "age-interval-sensitivity/input-manifest.json": "29c59ac308596444ee7abae1a1e4fe81e530157ee073dce5adc593a3fc99f4f4",
    "age-interval-sensitivity/config.json": "7488562b4878de2eb7ac14466c0732ce455711edb01ec80181aff91d74bbef9a",
    "age-interval-sensitivity/scores.csv": "408e65528999911c17aa5d9dc30336b0e1176d130f2746167bff8106d6c35098",
    "age-interval-sensitivity/summary.json": "2a1e979eeb338e789fbb57e7e75353ff9a2737d782a82173a6aa2be9038ff0e8",
    "age-interval-sensitivity/predictions-scored.csv": "28792bfc5a859654fb17211f77449c9b9de8309560f1145f91c3b8076d69d2e1",
    "age-interval-sensitivity/comparison.json": "29ebcf5719161541c4241436e56feb02e282559780d5225c1e2a2b450f7eeab1",
    "age-interval-sensitivity/age-bin-support.csv": "26ca6dc862790c71a3a7821b027413307dd2334856080a1b07e186177cfb8e01",
    "age-interval-sensitivity/prepared/dataset-19913.json": "c87ff7d092be696ba71e08594796fa06a85b174cd09188bce6dfd887e58bbade",
    "age-interval-sensitivity/predictions/site-13338.json": "46235c8db2bfe6b0fefc3932a468556a978e28209267bb11f0276a9ff1deecd3",
    "age-interval-sensitivity/predictions/site-28869.json": "01d81be1c9757e530f38014a888a86d35edd53c6233a7e240d4d64c6962c47a4",
    "age-interval-sensitivity/predictions/site-28872.json": "9b4dc854f9ecaeaf8688765a096d6b61c5fddda7e45f2a30817979d1c47be7e5",
}


@dataclass(frozen=True, slots=True)
class ScoreEpoch:
    """One count and prediction population, qualified under its executed scale rule."""

    role: str
    rows: dict[tuple[str, str, int], tuple[float, float]]
    hashes: dict[str, str]
    prepared: dict[str, dict[str, Any]]


def _read(root: Path, relative: str, hashes: dict[str, str]) -> bytes:
    path = root / relative
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Swedish score source is not a regular file: {relative}")
    body = path.read_bytes()
    hashes[relative] = sha256(body).hexdigest()
    return body


def _historical_ridge(
    training: list[dict[str, Any]],
    target: SiteCoordinate,
    bin_id: int,
    scale: float,
) -> dict[str, float]:
    """Independently solve the centered two-donor CLR ridge in closed form."""
    first, second = training
    a, b = [SiteCoordinate(p["latitude"], p["longitude"]) for p in training]

    def kernel(distance: float) -> float:
        return exp(-0.5 * (distance / scale) ** 2)

    singular = 1 - kernel(distance_km(a, b))
    contrast = (
        (kernel(distance_km(a, target)) - kernel(distance_km(b, target)))
        * singular
        / (singular**2 + 0.01)
    )
    x, y = [p["bins"][str(bin_id)]["counts"] for p in (first, second)]
    first_logs = {name: log(count + 0.5) for name, count in x.items()}
    second_logs = {name: log(count + 0.5) for name, count in y.items()}
    first_mean, second_mean = mean(first_logs.values()), mean(second_logs.values())
    masses = {
        name: exp(
            (1 + contrast) * (value - first_mean) / 2
            + (1 - contrast) * (second_logs[name] - second_mean) / 2
        )
        for name, value in first_logs.items()
    }
    total = sum(masses.values())
    return {name: value / total for name, value in masses.items()}


def _scale(
    role: str,
    config: dict[str, Any],
    dataset: str,
    training: dict[str, dict[str, Any]],
    target: SiteCoordinate,
) -> tuple[float, dict[str, Any] | None]:
    if role == CURRENT:
        return study._training_scale(config, dataset, training)
    return median(
        distance_km(target, SiteCoordinate(p["latitude"], p["longitude"]))
        for p in training.values()
    ), None


def _score_target(
    direct_rows: dict[tuple[str, str, int], dict[str, str]],
    expected: set[tuple[str, int]],
    config: dict[str, Any],
    prepared: dict[str, dict[str, Any]],
    dataset: str,
    packet: dict[str, Any],
    prediction_digest: str,
    role: str,
) -> dict[tuple[str, str, int], tuple[float, float]]:
    profile = prepared[dataset]
    target_site = config["sites"][dataset]
    training = {key: p for key, p in prepared.items() if key != dataset}
    target = SiteCoordinate(target_site["latitude"], target_site["longitude"])
    taxa = config["closed_taxa"]
    revision = "v2" if role == CURRENT else "v1"
    if (
        packet["schema_version"]
        != f"swedish-direct-pollen-held-out-predictions.{revision}"
        or packet["target_dataset_id"] != dataset
        or packet["target_site_id"] != profile["site_id"]
        or target_site["site_id"] != profile["site_id"]
        or (profile["latitude"], profile["longitude"])
        != (target.latitude, target.longitude)
        or (
            role == CURRENT
            and packet.get("evidence_posture")
            != "prior_exposed_development_not_confirmatory"
        )
    ):
        raise ValueError("Swedish prediction epoch or target owner differs")
    scale, provenance = _scale(role, config, dataset, training, target)
    for member, method_key in (
        ("fit_records", "method"),
        ("predictions", "candidate_id"),
    ):
        keys = [(row[method_key], row["bin_id"]) for row in packet[member]]
        if set(keys) != expected or len(keys) != len(expected):
            raise ValueError("Swedish score fit or prediction support differs")
    for fit in packet["fit_records"]:
        if fit["training_dataset_ids"] != sorted(training) or fit[
            "training_site_ids"
        ] != [training[p]["site_id"] for p in sorted(training)]:
            raise ValueError("Swedish training owner differs")
        if fit["method"] == "clr_rbf_ridge" and (
            not isclose(
                fit["length_scale_km"], scale, rel_tol=0, abs_tol=SCALE_TOLERANCE_KM
            )
            or fit.get("length_scale_provenance") != provenance
            or fit["ridge_penalty"] != 0.01
        ):
            raise ValueError("Swedish executed scale or its provenance differs")
    rows = {}
    for prediction in packet["predictions"]:
        method, bin_id = prediction["candidate_id"], prediction["bin_id"]
        key = (method, dataset, bin_id)
        score = direct_rows[key]
        native = profile["bins"][str(bin_id)]
        counts = native["counts"]
        fractions = prediction["predicted_fractions"]
        closed = sum(counts.values())
        full = native["all_nisp_count"]
        expected_score = {
            "target_site_id": profile["site_id"],
            "target_sample_count": str(native["sample_count"]),
            "target_closed_nisp_count": str(closed),
            "target_all_nisp_count": str(full),
            "target_excluded_nisp_count": str(full - closed),
            "bin_lower_cal_bp": str(bin_id * study.AGE_WIDTH),
            "bin_upper_cal_bp_exclusive": str((bin_id + 1) * study.AGE_WIDTH),
            "training_dataset_ids": ";".join(sorted(training)),
            "prediction_sha256": prediction_digest,
            "status": "scored",
        }
        if (
            prediction["target_dataset_id"] != dataset
            or prediction["target_site_id"] != profile["site_id"]
            or prediction["target_coordinate_used"] != target.as_dict()
            or prediction["training_dataset_ids"] != sorted(training)
            or prediction["taxon_denominator"] != taxa
            or prediction["target_outcome_input"]
            != "target count profile was not opened by this prediction process"
            or not len(taxa) == len(set(taxa)) == len(counts) == len(fractions)
            or set(taxa) != set(counts)
            or set(taxa) != set(fractions)
            or closed != native["closed_nisp_count"]
            or not 0 < closed <= full
            or any(score[name] != value for name, value in expected_score.items())
        ):
            raise ValueError(
                "Swedish score owner, denominator or prediction input differs"
            )
        if role == HISTORICAL and method == "clr_rbf_ridge":
            independent = _historical_ridge(
                list(training.values()), target, bin_id, scale
            )
            if any(
                not isclose(value, fractions[name], rel_tol=0, abs_tol=SCORE_TOLERANCE)
                for name, value in independent.items()
            ):
                raise ValueError(
                    "Archived ridge prediction differs from its executed scale"
                )
        mae = score_pollen(fractions, counts).mae_fraction
        hellinger = hellinger_distance(
            fractions, {k: v / closed for k, v in counts.items()}
        )
        if mae is None or any(
            not isclose(actual, float(score[name]), rel_tol=0, abs_tol=SCORE_TOLERANCE)
            for name, actual in (
                ("mae_fraction", mae),
                ("hellinger_distance", hellinger),
            )
        ):
            raise ValueError(
                "Swedish score differs from verified prediction and counts"
            )
        rows[key] = (mae, hellinger)
    return rows


def read_epoch(
    root: Path,
    config: dict[str, Any],
    role: str,
    *,
    unchanged_point: Path | None = None,
) -> ScoreEpoch:
    """Verify all method rows against saved predictions, explicit owners and count support."""
    if role not in (CURRENT, HISTORICAL):
        raise ValueError("Unsupported Swedish score epoch")
    hashes: dict[str, str] = {}
    prepared = {}
    for dataset in study.DATASETS:
        name = f"prepared/dataset-{dataset}.json"
        if unchanged_point is not None and dataset != "19913":
            body = _read(unchanged_point, name, {})
            hashes[f"point/{name}"] = sha256(body).hexdigest()
        else:
            body = _read(root, name, hashes)
        prepared[dataset] = json.loads(body)
    raw = _read(root, "scores.csv", hashes)
    score_rows = list(csv.DictReader(io.StringIO(raw.decode())))
    by_key = {
        (row["candidate_id"], row["target_dataset_id"], int(row["bin_id"])): row
        for row in score_rows
    }
    expected = {
        (method, bin_id)
        for method in study.METHODS
        for bin_id in config["common_age_bin_ids"]
    }
    if len(by_key) != len(score_rows) or set(by_key) != {
        (method, dataset, bin_id) for dataset in prepared for method, bin_id in expected
    }:
        raise ValueError("Swedish score table has missing or repeated support")
    verified = {}
    for dataset, profile in prepared.items():
        path = f"predictions/site-{profile['site_id']}.json"
        prediction = json.loads(_read(root, path, hashes))
        verified.update(
            _score_target(
                by_key,
                expected,
                config,
                prepared,
                dataset,
                prediction,
                hashes[path],
                role,
            )
        )
    return ScoreEpoch(role, verified, hashes, prepared)


def compare_epochs(
    point: ScoreEpoch, interval: ScoreEpoch, bins: set[int]
) -> dict[str, Any]:
    """Calculate equally weighted same-site contrasts within one executed scale epoch."""
    if point.role != interval.role:
        raise ValueError("Cannot pair different Swedish prediction scale epochs")
    if not bins:
        raise ValueError("Swedish paired score support is empty")
    expected = {
        (method, dataset, bin_id)
        for method in study.METHODS
        for dataset in study.DATASETS
        for bin_id in bins
    }
    original = {key: value for key, value in point.rows.items() if key[2] in bins}
    if set(original) != expected or set(interval.rows) != expected:
        raise ValueError("Swedish paired score support differs")
    for dataset in study.DATASETS:
        original_profile, interval_profile = (
            point.prepared[dataset],
            interval.prepared[dataset],
        )
        owner_fields = (
            "dataset_id",
            "site_id",
            "record_id",
            "group_id",
            "collection_unit",
            "latitude",
            "longitude",
        )
        if any(
            original_profile[name] != interval_profile[name] for name in owner_fields
        ):
            raise ValueError("Swedish paired physical owner differs")
        for bin_id in bins:
            a = original_profile["bins"][str(bin_id)]
            b = interval_profile["bins"][str(bin_id)]
            if a["counts"].keys() != b["counts"].keys() or (
                dataset != "19913" and a != b
            ):
                raise ValueError(
                    "Swedish paired taxon or unchanged-site support differs"
                )

    def macro(
        rows: Mapping[tuple[str, str, int], tuple[float, float]],
        method: str,
        metric: int,
    ) -> float:
        return mean(
            mean(rows[method, dataset, bin_id][metric] for bin_id in sorted(bins))
            for dataset in study.DATASETS
        )

    methods = {}
    for method in study.METHODS:
        point_mae, point_hellinger = (
            macro(original, method, metric) for metric in (0, 1)
        )
        interval_mae, interval_hellinger = (
            macro(interval.rows, method, metric) for metric in (0, 1)
        )
        methods[method] = {
            "paired_site_bin_targets": len(study.DATASETS) * len(bins),
            "original_same_support_site_macro_mae": point_mae,
            "interval_contained_site_macro_mae": interval_mae,
            "original_same_support_site_macro_hellinger": point_hellinger,
            "interval_contained_site_macro_hellinger": interval_hellinger,
            "delta_mae": interval_mae - point_mae,
            "delta_hellinger": interval_hellinger - point_hellinger,
        }
    return methods


def read_archived(repository: Path) -> dict[str, Any]:
    """Qualify saved point and interval scores as their preserved historical epoch."""
    archived: dict[str, str] = {}
    for name in ARCHIVED_SHA256:
        _read(repository / FAMILY, name, archived)
    if archived != ARCHIVED_SHA256:
        raise ValueError("Archived Swedish score, profile or declaration bytes changed")
    source_hashes: dict[str, str] = {}
    _read(repository, str(ARCHIVED_INTERVAL_ACTOR), source_hashes)
    manifest = json.loads(
        _read(repository, str(INTERVAL / "input-manifest.json"), source_hashes)
    )
    if source_hashes[str(ARCHIVED_INTERVAL_ACTOR)] != manifest["producer_sha256"]:
        raise ValueError("Archived Swedish interval producer differs from its manifest")
    history = compare(repository)
    hashes: dict[str, str] = {}
    point_config, interval_config = [
        json.loads(_read(repository, str(family / "config.json"), hashes))
        for family in (POINT, INTERVAL)
    ]
    prior = read_epoch(repository / POINT, point_config, HISTORICAL)
    interval = read_epoch(
        repository / INTERVAL,
        interval_config,
        HISTORICAL,
        unchanged_point=repository / POINT,
    )
    methods = compare_epochs(
        prior, interval, set(interval_config["common_age_bin_ids"])
    )
    saved = json.loads(_read(repository, str(INTERVAL / "comparison.json"), hashes))
    if set(methods) != set(saved["methods"]) or any(
        set(values) != set(saved["methods"][method])
        or any(
            not isclose(
                actual,
                saved["methods"][method][name],
                rel_tol=0,
                abs_tol=SCORE_TOLERANCE,
            )
            for name, actual in values.items()
        )
        for method, values in methods.items()
    ):
        raise ValueError("Archived Swedish same-epoch comparison differs")
    return {
        "executed_scale_policy": HISTORICAL,
        "declared_point_scale_policy": point_config["fixed_clr_rbf"]["distance_scale"],
        "declared_interval_scale_policy": interval_config["fixed_clr_rbf"][
            "distance_scale"
        ],
        "configuration_matches_execution": False,
        "recorded_point_producer_revision": "30686f5445179be884d61c4289cc28837bc863d7",
        "recorded_interval_producer_revision": "d2c1aae69b92efeaf3a2e90da0e52ee6edd024fa",
        "point_score_inputs_sha256": prior.hashes,
        "interval_score_inputs_sha256": interval.hashes,
        "comparison_inputs_sha256": {**hashes, **source_hashes},
        "protected_archived_inputs_sha256": archived,
        "scale_correspondence": history["folds"],
        "methods": methods,
    }
