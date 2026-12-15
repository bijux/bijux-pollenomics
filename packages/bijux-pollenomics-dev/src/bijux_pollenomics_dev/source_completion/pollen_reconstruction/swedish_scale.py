"""Compare historical target-distance scales with current training-pair scales."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from statistics import median
from typing import Any

from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as study

FAMILY = Path("docs/report/pollen-reconstruction")
SCALE_TOLERANCE_KM = 1e-9


def _read(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def compare(repository: Path) -> dict[str, Any]:
    """Read all retained Swedish ridge fits and identify both scale rules."""
    direct = repository / FAMILY / "swedish-direct-pollen"
    interval = repository / FAMILY / "age-interval-sensitivity"
    config, config_digest = _read(direct / "config.json")
    profiles = {}
    hashes = {"config": config_digest}
    for key in study.DATASETS:
        profiles[key], hashes[f"profile:{key}"] = _read(
            direct / f"prepared/dataset-{key}.json"
        )
    entries = []
    for target, profile in profiles.items():
        training = {key: value for key, value in profiles.items() if key != target}
        coord = SiteCoordinate(profile["latitude"], profile["longitude"])
        target_distances = [
            distance_km(coord, SiteCoordinate(value["latitude"], value["longitude"]))
            for value in training.values()
        ]
        historical = median(target_distances)
        current, provenance = study._training_scale(config, target, training)
        row = {
            "target_dataset_id": target,
            "target_site_id": profile["site_id"],
            "training_dataset_ids": sorted(training),
            "target_distances_km": target_distances,
            "historical_scale_km": historical,
            "training_pair_scale_km": current,
            "current_provenance": provenance,
        }
        for kind, family, expected in (
            ("point", direct, 13),
            ("interval", interval, 4),
        ):
            prediction, digest = _read(
                family / f"predictions/site-{profile['site_id']}.json"
            )
            hashes[f"{kind}:{target}"] = digest
            fits = [
                r for r in prediction["fit_records"] if r["method"] == "clr_rbf_ridge"
            ]
            predicted = [
                r
                for r in prediction["predictions"]
                if r["candidate_id"] == "clr_rbf_ridge"
            ]
            if (
                prediction["schema_version"]
                != "swedish-direct-pollen-held-out-predictions.v1"
                or prediction["target_dataset_id"] != target
                or prediction["target_site_id"] != profile["site_id"]
                or len(fits) != expected
                or len(predicted) != expected
            ):
                raise ValueError("Retained target or fit population differs")
            fit_bins = {v["bin_id"] for v in fits}
            prediction_bins = {v["bin_id"] for v in predicted}
            if len(fit_bins) != expected or fit_bins != prediction_bins:
                raise ValueError("Retained ridge bin identity differs")
            for fit in fits:
                if (
                    sorted(fit["training_dataset_ids"]) != sorted(training)
                    or sorted(fit["training_site_ids"])
                    != sorted(value["site_id"] for value in training.values())
                    or not math.isclose(
                        fit["length_scale_km"],
                        historical,
                        rel_tol=0.0,
                        abs_tol=SCALE_TOLERANCE_KM,
                    )
                ):
                    raise ValueError(
                        "Retained fit differs from the historical scale rule"
                    )
            for prediction_row in predicted:
                if (
                    prediction_row["target_dataset_id"] != target
                    or prediction_row["target_site_id"] != profile["site_id"]
                    or sorted(prediction_row["training_dataset_ids"])
                    != sorted(training)
                    or prediction_row["target_outcome_input"]
                    != "target count profile was not opened by this prediction process"
                ):
                    raise ValueError("Retained prediction ownership differs")
            row[f"{kind}_fit_count"] = len(fits)
        entries.append(row)
    return {
        "folds": entries,
        "source_sha256": hashes,
        "historical_scale_tolerance_km": SCALE_TOLERANCE_KM,
        "scope": (
            "Compares retained fit metadata with recomputed scale rules; "
            "does not certify historical prediction bytes, floating-point "
            "error, chronology sensitivity or ecological validity."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(compare(Path.cwd()), indent=2, sort_keys=True))
