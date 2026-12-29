"""Independently review represented Swedish direct-pollen score products."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
import csv
import hashlib
import io
from itertools import combinations
import json
import math
from typing import Any

CSV_SCHEMAS: dict[str, tuple[str, ...]] = {
    "cohort.csv": (
        "site",
        "neotoma_dataset_id",
        "neotoma_site_id",
        "collection_unit",
        "source_file",
        "source_database",
        "dataset_doi",
        "dataset_pi",
        "collection_date",
        "latitude_wgs84",
        "longitude_wgs84",
        "chronology_id",
        "chronology_name",
        "age_units",
        "age_point_min_cal_bp",
        "age_point_max_cal_bp",
        "sample_age_uncertainty",
        "sample_count",
        "native_nisp_count",
        "closed_taxon_nisp_count",
        "excluded_nisp_count",
        "closed_taxon_share",
        "allowed_use",
        "pollen_ready",
        "lra_ready",
        "basin_radius",
        "ppe_fall_speed",
    ),
    "scores.csv": (
        "candidate_id",
        "target_dataset_id",
        "target_site_id",
        "target_site",
        "bin_id",
        "bin_lower_cal_bp",
        "bin_upper_cal_bp_exclusive",
        "target_sample_count",
        "target_closed_nisp_count",
        "target_all_nisp_count",
        "target_excluded_nisp_count",
        "status",
        "mae_fraction",
        "hellinger_distance",
        "training_dataset_ids",
        "prediction_sha256",
    ),
    "predictions-scored.csv": (
        "candidate_id",
        "target_dataset_id",
        "target_site_id",
        "bin_id",
        "taxon",
        "observed_count",
        "predicted_fraction",
        "target_outcome_opened_after_saved_prediction",
    ),
}


def _csv_rows(content: bytes, name: str) -> list[dict[str, str]]:
    """Read one exact schema without accepting ambiguous field names or rows."""
    with io.StringIO(content.decode("utf-8"), newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if tuple(reader.fieldnames or ()) != CSV_SCHEMAS[name]:
            raise ValueError(f"Swedish {name} CSV header differs")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError(f"Swedish {name} CSV row width differs")
    return rows


def _json_unique(content: bytes) -> Any:
    """Reject duplicate object names at every depth before interpreting JSON."""

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Swedish JSON object contains duplicate key: {key}")
            result[key] = value
        return result

    return json.loads(content, object_pairs_hook=unique)


def _close(actual: object, expected: float, context: str, *, legacy: bool) -> None:
    if isinstance(actual, bool):
        raise ValueError(f"Swedish {context} is not numeric")
    try:
        number = float(actual)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Swedish {context} is not numeric") from exc
    matches = (
        math.isclose(number, expected, rel_tol=1e-14, abs_tol=0)
        if legacy
        else number == expected
    )
    if not math.isfinite(number) or not matches:
        raise ValueError(f"Swedish {context} differs from frozen source")


def _hellinger(predicted: list[float], observed: list[float]) -> float:
    """Retain represented root differences without cancellation or underflow."""
    if len(predicted) != len(observed) or not predicted:
        raise ValueError("Swedish Hellinger axes differ")
    return math.hypot(
        *(
            (p - o) / (math.sqrt(p) + math.sqrt(o)) if p or o else 0.0
            for p, o in zip(predicted, observed, strict=True)
        )
    ) / math.sqrt(2.0)


def _check_ranking(
    expected: dict[str, float], reported: dict[str, float], *, legacy: bool
) -> None:
    """Reject changed ordering and historical differences below comparison precision."""
    methods = sorted(expected)
    for index, left in enumerate(methods):
        for right in methods[index + 1 :]:
            a, b = expected[left], expected[right]
            x, y = reported[left], reported[right]
            if legacy and math.isclose(a, b, rel_tol=2e-14, abs_tol=0):
                raise ValueError("Swedish historical ranking is numerically unresolved")
            if (a < b) != (x < y) or (a > b) != (x > y):
                raise ValueError("Swedish reported ranking differs")


def _closed_finite_prediction(fractions: dict[str, Any]) -> bool:
    return all(
        type(value) in (int, float) and 0 <= value <= 1 for value in fractions.values()
    ) and math.isclose(math.fsum(fractions.values()), 1, rel_tol=0, abs_tol=1e-9)


def _fold_key(row: dict[str, Any], method_field: str) -> tuple[int, str]:
    bin_id, method = row.get("bin_id"), row.get(method_field)
    if type(bin_id) is not int or not isinstance(method, str):
        raise ValueError("Swedish prediction site, bin or method roster differs")
    return bin_id, method


def _verify_scale_owners(
    fits: list[dict[str, Any]],
    dataset: str,
    site: str,
    training_datasets: list[str],
    training_sites: list[str],
) -> None:
    training_groups = [f"neotoma-site:{owner}" for owner in training_sites]
    training_pairs = (
        [list(pair) for pair in combinations(training_sites, 2)]
        if len(training_sites) > 2
        else None
    )
    for fit in fits:
        if fit["method"] != "clr_rbf_ridge":
            continue
        provenance = fit.get("length_scale_provenance")
        if (
            not isinstance(provenance, dict)
            or provenance.get("target_dataset_id") != dataset
            or provenance.get("target_site_id") != site
            or provenance.get("training_dataset_ids") != training_datasets
            or provenance.get("training_site_ids") != training_sites
            or provenance.get("training_group_ids") != training_groups
            or ("training_pairs" in provenance) != (training_pairs is not None)
            or provenance.get("training_pairs") != training_pairs
        ):
            raise ValueError(
                "Swedish fitted scale provenance differs from its training complement"
            )


def ordered_fold_rows(
    rows: list[dict[str, Any]],
    method_field: str,
    bins: set[int],
    methods: tuple[str, ...],
) -> list[dict[str, Any]]:
    """Require a unique full bin-by-method roster before ordering rows."""
    keys = [_fold_key(row, method_field) for row in rows]
    expected = {(bin_id, method) for bin_id in bins for method in methods}
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError("Swedish prediction site, bin or method roster differs")
    return sorted(
        rows, key=lambda row: (row["bin_id"], methods.index(row[method_field]))
    )


def frozen_predictions(
    read_prediction: Callable[[str], bytes],
    config: dict[str, Any],
    owner_mode: bool,
    target_sites: dict[str, str],
    methods: tuple[str, ...],
    expected_sha256: dict[str, str] | None,
) -> dict[str, tuple[dict[str, Any], str]]:
    """Validate every captured fold and target before any observed response opens."""
    sites = config["sites"]
    if set(sites) != set(target_sites) or any(
        target_sites[dataset] != site.get("site_id") for dataset, site in sites.items()
    ):
        raise ValueError("Swedish prediction site owner roster differs")
    if expected_sha256 is not None and set(expected_sha256) != set(sites):
        raise ValueError("Swedish score stage owner census differs")
    declared_bins = config["common_age_bin_ids"]
    bins = set(declared_bins)
    if (
        not declared_bins
        or any(type(bin_id) is not int for bin_id in declared_bins)
        or len(bins) != len(declared_bins)
    ):
        raise ValueError("Swedish configured common-bin roster is invalid")
    taxa = config["closed_taxa"]
    result = {}
    for dataset, site in sites.items():
        site_id = site["site_id"]
        name = f"dataset-{dataset}.json" if owner_mode else f"site-{site_id}.json"
        body = read_prediction(name)
        digest = hashlib.sha256(body).hexdigest()
        if expected_sha256 is not None and digest != expected_sha256[dataset]:
            raise ValueError("Swedish prediction differs from its independent freeze")
        saved = _json_unique(body)
        if (
            saved.get("schema_version")
            != (
                "swedish-direct-pollen-held-out-predictions.v3"
                if owner_mode
                else "swedish-direct-pollen-held-out-predictions.v2"
            )
            or saved.get("evidence_posture")
            != "prior_exposed_development_not_confirmatory"
        ):
            raise ValueError(
                "Historical Swedish predictions lack declared training-scale provenance"
            )
        withheld = sorted(
            key for key, entry in sites.items() if entry["site_id"] == site_id
        )
        training = sorted(set(sites) - set(withheld))
        training_sites = (
            sorted({sites[key]["site_id"] for key in training})
            if owner_mode
            else [sites[key]["site_id"] for key in training]
        )
        if (
            saved.get("target_dataset_id") != dataset
            or saved.get("target_site_id") != site_id
            or (owner_mode and saved.get("withheld_dataset_ids") != withheld)
            or (not owner_mode and withheld != [dataset])
        ):
            raise ValueError("Swedish prediction identity differs from scored target")
        coordinate = {"latitude": site["latitude"], "longitude": site["longitude"]}
        saved["predictions"] = ordered_fold_rows(
            saved["predictions"], "candidate_id", bins, methods
        )
        saved["fit_records"] = ordered_fold_rows(
            saved["fit_records"], "method", bins, methods
        )
        if any(
            row.get("target_dataset_id") != dataset
            or row.get("target_site_id") != site_id
            or row.get("target_coordinate_used") != coordinate
            or row.get("target_outcome_input")
            != "target count profile was not opened by this prediction process"
            or row.get("training_dataset_ids") != training
            or row.get("taxon_denominator") != taxa
            or not isinstance(row.get("predicted_fractions"), dict)
            or set(row["predicted_fractions"]) != set(taxa)
            or not _closed_finite_prediction(row["predicted_fractions"])
            for row in saved["predictions"]
        ) or any(
            row.get("training_dataset_ids") != training
            or row.get("training_site_ids") != training_sites
            for row in saved["fit_records"]
        ):
            raise ValueError(
                "Swedish prediction row owner, coordinate or training complement differs"
            )
        _verify_scale_owners(
            saved["fit_records"], dataset, site_id, training, training_sites
        )
        result[dataset] = saved, digest
    return result


def review_scored_products(
    files: dict[str, bytes],
    frozen: dict[str, str],
    targets: dict[str, str],
    methods: set[str],
    bins: set[int],
    taxa: set[str],
    prepared: dict[str, str] | None = None,
) -> None:
    """Reconstruct scores from frozen predictions and prepared observed counts.

    The prior caller owns source authentication, physical custody and roster
    selection. This review checks their represented numerical correspondence.
    """
    profiles: dict[str, Any] = {}
    predictions: dict[tuple[str, str, int], dict[str, Any]] = {}
    schemas = set()
    for dataset, owner in targets.items():
        profile_bytes = files[f"prepared/dataset-{dataset}.json"]
        if (
            prepared is not None
            and hashlib.sha256(profile_bytes).hexdigest() != prepared[dataset]
        ):
            raise ValueError("Swedish prepared observation snapshot differs")
        profile = _json_unique(profile_bytes)
        if profile.get("dataset_id") != dataset or profile.get("site_id") != owner:
            raise ValueError("Swedish profile owner differs")
        profiles[dataset] = profile
        dataset_path = f"predictions/dataset-{dataset}.json"
        raw_prediction = files[
            dataset_path if dataset_path in files else f"predictions/site-{owner}.json"
        ]
        if hashlib.sha256(raw_prediction).hexdigest() != frozen[dataset]:
            raise ValueError("Swedish frozen prediction identity differs")
        prediction = _json_unique(raw_prediction)
        schema = prediction.get("schema_version")
        posture = prediction.get("evidence_posture")
        if schema == "swedish-direct-pollen-held-out-predictions.v1":
            if posture is not None:
                raise ValueError("Historical Swedish prediction posture differs")
        elif schema in {
            "swedish-direct-pollen-held-out-predictions.v2",
            "swedish-direct-pollen-held-out-predictions.v3",
        }:
            if posture != "prior_exposed_development_not_confirmatory":
                raise ValueError("Swedish prediction posture differs")
        else:
            raise ValueError("Swedish prediction source version is unknown")
        schemas.add(schema)
        if (
            prediction.get("target_dataset_id") != dataset
            or prediction.get("target_site_id") != owner
        ):
            raise ValueError("Swedish prediction owner differs")
        owner_mode = schema == "swedish-direct-pollen-held-out-predictions.v3"
        withheld = sorted(item for item, site in targets.items() if site == owner)
        train_ids = sorted(set(targets) - (set(withheld) if owner_mode else {dataset}))
        train_sites = (
            sorted({targets[item] for item in train_ids})
            if owner_mode
            else [targets[item] for item in train_ids]
        )
        if owner_mode and prediction.get("withheld_dataset_ids") != withheld:
            raise ValueError("Swedish withheld site datasets differ")
        fit_keys = set()
        for fit in prediction["fit_records"]:
            bin_id, method = _fold_key(fit, "method")
            fit_key = (method, bin_id)
            if (
                fit_key in fit_keys
                or fit.get("training_dataset_ids") != train_ids
                or fit.get("training_site_ids") != train_sites
            ):
                raise ValueError("Swedish fit identity or training roster differs")
            fit_keys.add(fit_key)
        if fit_keys != {(method, bin_id) for method in methods for bin_id in bins}:
            raise ValueError("Swedish fit roster differs")
        if schema != "swedish-direct-pollen-held-out-predictions.v1":
            _verify_scale_owners(
                prediction["fit_records"], dataset, owner, train_ids, train_sites
            )
        for row in prediction["predictions"]:
            bin_id, method = _fold_key(row, "candidate_id")
            key = (method, dataset, bin_id)
            if key in predictions:
                raise ValueError("Swedish prediction identity is duplicated")
            if (
                row.get("target_dataset_id") != dataset
                or row.get("target_site_id") != owner
                or row.get("target_coordinate_used")
                != {
                    "latitude": profile["latitude"],
                    "longitude": profile["longitude"],
                }
                or row.get("training_dataset_ids") != train_ids
                or row.get("taxon_denominator") != sorted(taxa)
                or row.get("target_outcome_input")
                != "target count profile was not opened by this prediction process"
            ):
                raise ValueError(
                    "Swedish prediction owner, coordinate, training roster or taxon denominator differs"
                )
            predictions[key] = row
    if schemas not in (
        {"swedish-direct-pollen-held-out-predictions.v1"},
        {"swedish-direct-pollen-held-out-predictions.v2"},
        {"swedish-direct-pollen-held-out-predictions.v3"},
    ):
        raise ValueError("Swedish prediction source versions differ")
    legacy = schemas == {"swedish-direct-pollen-held-out-predictions.v1"}
    owner_mode = schemas == {"swedish-direct-pollen-held-out-predictions.v3"}
    expected = {(m, d, b) for m in methods for d in targets for b in bins}
    if set(predictions) != expected:
        raise ValueError("Swedish prediction roster differs")
    details = _csv_rows(files["predictions-scored.csv"], "predictions-scored.csv")
    lookup = {}
    for row in details:
        detail_key = (
            row["candidate_id"],
            row["target_dataset_id"],
            int(row["bin_id"]),
            row["taxon"],
        )
        if detail_key in lookup:
            raise ValueError("Swedish scored taxon identity is duplicated")
        lookup[detail_key] = row
    if set(lookup) != {(*key, t) for key in expected for t in taxa}:
        raise ValueError("Swedish scored taxon roster differs")
    scores = _csv_rows(files["scores.csv"], "scores.csv")
    rows = {}
    for row in scores:
        key = (row["candidate_id"], row["target_dataset_id"], int(row["bin_id"]))
        if key in rows:
            raise ValueError("Swedish score identity is duplicated")
        rows[key] = row
    if set(rows) != expected:
        raise ValueError("Swedish score roster differs")
    reconstructed: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)
    for method, dataset, bin_id in sorted(expected):
        profile = profiles[dataset]
        observed = profile["bins"][str(bin_id)]
        counts = observed["counts"]
        fractions = predictions[(method, dataset, bin_id)]["predicted_fractions"]
        if set(counts) != taxa or set(fractions) != taxa:
            raise ValueError("Swedish score taxon denominator differs")
        if any(type(value) is not int or value < 0 for value in counts.values()):
            raise ValueError("Swedish source counts are invalid")
        total = sum(counts.values())
        if total <= 0 or total > 2**53 or observed.get("closed_nisp_count") != total:
            raise ValueError("Swedish source count total is invalid")
        if (
            type(observed["all_nisp_count"]) is not int
            or observed["all_nisp_count"] < total
            or type(observed["sample_count"]) is not int
            or observed["sample_count"] <= 0
        ):
            raise ValueError("Swedish source denominators are invalid")
        if any(type(value) not in (int, float) for value in fractions.values()):
            raise ValueError("Swedish prediction fractions must be numeric")
        vector = [float(fractions[t]) for t in sorted(taxa)]
        if any(
            not math.isfinite(p) or not 0 <= p <= 1 for p in vector
        ) or not math.isclose(math.fsum(vector), 1, rel_tol=0, abs_tol=1e-9):
            raise ValueError("Swedish prediction composition is invalid")
        errors = []
        observed_values = []
        for taxon in sorted(taxa):
            detail = lookup[(method, dataset, bin_id, taxon)]
            expected_count = counts[taxon]
            p = float(fractions[taxon])
            if (
                detail["target_site_id"] != targets[dataset]
                or detail["observed_count"] != str(expected_count)
                or detail["target_outcome_opened_after_saved_prediction"] != "True"
            ):
                raise ValueError("Swedish scored observation differs from source")
            try:
                saved_fraction = float(detail["predicted_fraction"])
            except (TypeError, ValueError) as exc:
                raise ValueError("Swedish scored prediction is invalid") from exc
            if not math.isfinite(saved_fraction) or saved_fraction != p:
                raise ValueError("Swedish scored prediction differs from frozen source")
            o = expected_count / total
            errors.append(abs(p - o))
            observed_values.append(o)
        mae = sum(errors) / len(errors)
        hellinger = _hellinger(vector, observed_values)
        row = rows[(method, dataset, bin_id)]
        if (
            row["status"] != "scored"
            or row["target_site_id"] != targets[dataset]
            or row["target_site"] != profile["site"]
            or row["prediction_sha256"] != frozen[dataset]
            or row["target_closed_nisp_count"] != str(total)
            or row["target_all_nisp_count"] != str(observed["all_nisp_count"])
            or row["target_excluded_nisp_count"]
            != str(observed["all_nisp_count"] - total)
            or row["target_sample_count"] != str(observed["sample_count"])
            or row["bin_lower_cal_bp"] != str(bin_id * 500)
            or row["bin_upper_cal_bp_exclusive"] != str((bin_id + 1) * 500)
            or row["training_dataset_ids"]
            != ";".join(predictions[(method, dataset, bin_id)]["training_dataset_ids"])
        ):
            raise ValueError("Swedish score owner or denominator differs")
        _close(row["mae_fraction"], mae, "MAE", legacy=legacy)
        _close(
            row["hellinger_distance"], hellinger, "Hellinger distance", legacy=legacy
        )
        reconstructed[(method, targets[dataset])].append((mae, hellinger))
    summary = _json_unique(files["summary.json"])
    if set(summary) != methods:
        raise ValueError("Swedish summary methods differ")
    label_sets = {
        owner: sorted(
            {
                profiles[dataset]["site"]
                for dataset, site in targets.items()
                if site == owner
            }
        )
        for owner in set(targets.values())
    }
    if any(
        not isinstance(value, str) or not value
        for values in label_sets.values()
        for value in values
    ):
        raise ValueError("Swedish site labels are missing")
    labels = {owner: values[0] for owner, values in label_sets.items()}
    if legacy and (
        any(len(values) != 1 for values in label_sets.values())
        or len(set(labels.values())) != len(labels)
    ):
        raise ValueError("Swedish historical labels cannot identify owners")
    expected_maes: dict[str, float] = {}
    reported_maes: dict[str, float] = {}
    expected_hellingers: dict[str, float] = {}
    reported_hellingers: dict[str, float] = {}
    for method in methods:
        entry = summary[method]
        if (
            not legacy
            and entry.get("site_grouping_schema")
            != ("neotoma-site-id.v2" if owner_mode else "neotoma-site-id.v1")
        ) or (legacy and "site_grouping_schema" in entry):
            raise ValueError("Swedish summary grouping schema differs")
        if entry["attempted"] != len(targets) * len(bins) or entry["scored"] != len(
            targets
        ) * len(bins):
            raise ValueError("Swedish summary denominator differs")
        site_means = {}
        owner_order = list(
            dict.fromkeys(targets[dataset] for dataset in sorted(targets))
        )
        for owner in owner_order:
            values = reconstructed[(method, owner)]
            expected_count = len(bins) * sum(site == owner for site in targets.values())
            if len(values) != expected_count:
                raise ValueError("Swedish owner bin roster differs")
            site_means[owner] = (
                sum(v[0] for v in values) / len(values),
                sum(v[1] for v in values) / len(values),
            )
        by_site = entry["per_site"]
        if set(by_site) != (set(labels.values()) if legacy else set(targets.values())):
            raise ValueError("Swedish summary admitted site IDs differ")
        if owner_mode and (
            entry.get("physical_sites") != len(site_means)
            or entry.get("site_bins") != len(site_means) * len(bins)
        ):
            raise ValueError("Swedish physical-site denominator differs")
        for owner in site_means:
            site = by_site[labels[owner] if legacy else owner]
            if site["scored_bins"] != len(bins):
                raise ValueError("Swedish summary site bin count differs")
            if not legacy and (
                site.get("site_labels") != label_sets[owner]
                or site.get("dataset_ids")
                != sorted(
                    dataset for dataset, site_id in targets.items() if site_id == owner
                )
                or (
                    owner_mode
                    and site.get("scored_dataset_bins")
                    != len(bins) * sum(site_id == owner for site_id in targets.values())
                )
            ):
                raise ValueError("Swedish summary owner metadata differs")
            _close(
                site["site_macro_mae_fraction"],
                site_means[owner][0],
                "site MAE",
                legacy=legacy,
            )
            _close(
                site["site_macro_hellinger"],
                site_means[owner][1],
                "site Hellinger",
                legacy=legacy,
            )
        expected_maes[method] = sum(v[0] for v in site_means.values()) / len(site_means)
        expected_hellingers[method] = sum(v[1] for v in site_means.values()) / len(
            site_means
        )
        _close(
            entry["site_macro_mae_fraction"],
            expected_maes[method],
            "macro MAE",
            legacy=legacy,
        )
        _close(
            entry["site_macro_hellinger"],
            expected_hellingers[method],
            "macro Hellinger",
            legacy=legacy,
        )
        reported_maes[method] = float(entry["site_macro_mae_fraction"])
        reported_hellingers[method] = float(entry["site_macro_hellinger"])
    _check_ranking(expected_maes, reported_maes, legacy=legacy)
    _check_ranking(expected_hellingers, reported_hellingers, legacy=legacy)
