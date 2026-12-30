"""Certify one fresh training-only Swedish ridge fit as an exact represented system."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

import numpy as np

from bijux_pollenomics.analysis.lra_validation.contracts import Fold
from bijux_pollenomics.analysis.lra_validation.spatial import (
    SiteCoordinate,
    SpatialConfig,
    fit_spatial_model,
    half_count_composition,
)
from bijux_pollenomics.analysis.lra_validation.spatial import model as spatial_model
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics.analysis.lra_validation.spatial.model import _basis
from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as study

from .represented import encode_system, exact_float

STUDY = Path("docs/report/pollen-reconstruction/swedish-direct-pollen")
SOURCE_HASHES = {
    "input-manifest.json": "7fd3e2a94aecbc99c23df84f888368cf23dba42121eba92b1c4eb582ae4a991f",
    "config.json": "9e330aec087180acb11638f544e773f53b6ffc1444da4e4d9840e53ad1849fd0",
    "prepared/dataset-19913.json": "fad881f64fae9fcf632854068274375f4f842398cfe2255ba71b68e9a6335d79",
    "prepared/dataset-54001.json": "3231eb8ca83f99b3ecdeca8eb8aacc7f60c4bbf2547dca2c0e2c23a98e98b520",
    "predictions/site-28869.json": "58c8396d849c4b2275b111a35c7605b61c8cc0456bbbe870e8d3cf6713a7e52d",
}
PRODUCER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_direct_pollen.py"
)
PRODUCER_SHA = "fab9122bd0a9c8cee7feca60d4d407818fa1556eeb2e08893f4b05709d4fc8c2"
MODEL = Path(
    "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/model.py"
)
MODEL_SHA = "6e4feab4fd60206455c70033194f7ed9e98c4c11a1bcf11e6b133874cd6f2fdd"
CURRENT_MODEL_SHA = "0f4c542de712ba515bb2f2348ad3b3b1b817b14860634727aa49db07b28b89b7"
TARGET = "53995"
TRAIN = ("19913", "54001")
BIN = "-1"


def _read(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Pinned source differs: {path}")
    return data


def _model_source_identity(repository: Path, imported_path: Path) -> tuple[str, str]:
    """Compare selected and imported source files with reviewed source identities."""
    digest = sha256((repository / MODEL).read_bytes()).hexdigest()
    epochs = {
        MODEL_SHA: "retained_model_source",
        CURRENT_MODEL_SHA: "current_model_source",
    }
    if digest not in epochs:
        raise ValueError(f"Pinned source differs: {repository / MODEL}")
    if sha256(imported_path.read_bytes()).hexdigest() != digest:
        raise ValueError("Imported spatial model differs from pinned source")
    return epochs[digest], digest


def source_report(repository: Path, checker: Path) -> dict[str, Any]:
    """Fit from pinned training inputs, then check its represented normal equations."""
    repository = repository.resolve()
    _read(repository / PRODUCER, PRODUCER_SHA)
    model_epoch, model_digest = _model_source_identity(
        repository, Path(spatial_model.__file__)
    )
    if sha256(Path(study.__file__).read_bytes()).hexdigest() != PRODUCER_SHA:
        raise ValueError("Imported Swedish producer differs from pinned source")
    payloads = {
        name: _read(repository / STUDY / name, digest)
        for name, digest in SOURCE_HASHES.items()
    }
    config = json.loads(payloads["config.json"])
    training = {
        key: json.loads(payloads[f"prepared/dataset-{key}.json"]) for key in TRAIN
    }
    target = config["sites"][TARGET]
    scale, provenance = study._training_scale(config, TARGET, training)
    fold = Fold(
        f"swedish-neotoma-site:{target['site_id']}:bin:{BIN}",
        tuple(training[k]["record_id"] for k in TRAIN),
        (target["record_id"],),
        tuple(training[k]["group_id"] for k in TRAIN),
        (target["group_id"],),
    )
    compositions = {
        training[k]["group_id"]: half_count_composition(
            training[k]["bins"][BIN]["counts"]
        )
        for k in TRAIN
    }
    coordinates = {
        training[k]["group_id"]: SiteCoordinate(
            training[k]["latitude"], training[k]["longitude"]
        )
        for k in TRAIN
    }
    model = fit_spatial_model(
        fold,
        compositions,
        coordinates,
        config=SpatialConfig(
            scale, 0.01, f"swedish-neotoma-exact-taxon-500bp:{target['site_id']}:{BIN}"
        ),
        input_ids=fold.train_record_ids,
        dependency_graph=dict.fromkeys(fold.train_record_ids, ()),
    )
    target_coordinate = SiteCoordinate(target["latitude"], target["longitude"])
    prediction = model.predict(
        target_group_id=target["group_id"],
        coordinate=target_coordinate,
        support_id=model.config.support_id,
    )
    artifacts = repository / "artifacts"
    if artifacts.is_symlink() or not artifacts.is_dir():
        raise ValueError("An owned artifacts directory is required")
    with tempfile.TemporaryDirectory(prefix="swedish-ridge-", dir=artifacts) as name:
        work = Path(name)
        manifest_sha256 = study.prepare(
            repository / "data/neotoma/raw/neotoma_pollen_dataset_downloads",
            work,
            repository / STUDY / "config.json",
        )
        actual_manifest = json.loads((work / "input-manifest.json").read_bytes())
        archived_manifest = json.loads(payloads["input-manifest.json"])
        if actual_manifest["source_files"] != archived_manifest["source_files"]:
            raise ValueError("Swedish ridge replay raw source edition differs")
        for key in TRAIN:
            relative = f"prepared/dataset-{key}.json"
            if (work / relative).read_bytes() != payloads[relative]:
                raise ValueError("Swedish ridge training source replay differs")
        (work / "prepared" / f"dataset-{TARGET}.json").unlink()
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        paths = [
            repository / "packages/bijux-pollenomics-dev/src",
            repository / "packages/bijux-pollenomics/src",
            repository / "packages/bijux-pollenomics-lra/src",
        ]
        environment["PYTHONPATH"] = os.pathsep.join(map(str, paths))
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "bijux_pollenomics_dev.source_completion.swedish_direct_pollen",
                "predict",
                "--target-dataset-id",
                TARGET,
                "--workdir",
                str(work),
                "--config",
                str(repository / STUDY / "config.json"),
                "--expected-manifest-sha256",
                manifest_sha256,
            ],
            cwd=repository,
            env=environment,
            capture_output=True,
            check=False,
            timeout=60,
        )
        if result.returncode != 0:
            raise ValueError("Maintained prediction replay refused")
        replay = json.loads((work / "predictions/site-28869.json").read_bytes())
    fits = [
        row
        for row in replay["fit_records"]
        if row["method"] == "clr_rbf_ridge" and str(row["bin_id"]) == BIN
    ]
    predicted = [
        row
        for row in replay["predictions"]
        if row["candidate_id"] == "clr_rbf_ridge" and str(row["bin_id"]) == BIN
    ]
    if (
        len(fits) != 1
        or len(predicted) != 1
        or fits[0]["model_sha256"] != model.model_sha256
        or fits[0]["prediction_sha256"] != prediction.prediction_sha256
        or fits[0]["length_scale_provenance"] != provenance
        or predicted[0]["predicted_fractions"] != dict(prediction.fractions)
    ):
        raise ValueError("Reconstructed fit differs from maintained prediction replay")
    features = np.asarray(
        [
            [
                _basis(distance_km(a, b), model.config.length_scale_km)
                for b in model.centres
            ]
            for a in model.centres
        ],
        dtype=np.float64,
    )
    logs = np.log(
        np.asarray(
            [[compositions[g][t] for t in model.taxa] for g in model.groups],
            dtype=np.float64,
        )
    )
    responses = logs - logs.mean(axis=1, keepdims=True)
    feature_mean = features.mean(axis=0)
    response_mean = responses.mean(axis=0)
    if (
        tuple(map(float, feature_mean)) != model.feature_mean
        or tuple(map(float, response_mean)) != model.clr_mean
    ):
        raise ValueError("Represented preprocessing differs from fitted state")
    design = features - feature_mean
    centered = responses - response_mean
    claims, maximum_bound, matrix_scale = encode_system(
        design, centered, np.asarray(model.coefficients), model.config.ridge_penalty
    )
    checked = subprocess.run(
        [str(checker)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if checked.returncode != 0 or checked.stdout != b"ridge-residual-accepted\n":
        raise ValueError("Ridge residual checker refused")
    target_weights = tuple(
        exact_float(
            _basis(distance_km(target_coordinate, centre), model.config.length_scale_km)
            - model.feature_mean[index]
        )
        for index, centre in enumerate(model.centres)
    )
    linear_bound = maximum_bound * sum(map(abs, target_weights), Fraction())
    historical = json.loads(payloads["predictions/site-28869.json"])
    old_fits = [
        row
        for row in historical["fit_records"]
        if row["method"] == "clr_rbf_ridge" and str(row["bin_id"]) == BIN
    ]
    if (
        len(old_fits) != 1
        or historical["schema_version"]
        != "swedish-direct-pollen-held-out-predictions.v1"
        or old_fits[0]["model_sha256"] == model.model_sha256
        or old_fits[0].get("length_scale_provenance") is not None
        or old_fits[0]["length_scale_km"] == scale
    ):
        raise ValueError("Historical fit disposition differs")
    return {
        "target_dataset_id": TARGET,
        "bin_id": int(BIN),
        "training_dataset_ids": list(TRAIN),
        "taxa": list(model.taxa),
        "model_sha256": model.model_sha256,
        "prediction_sha256": prediction.prediction_sha256,
        "length_scale_km": scale,
        "ridge_penalty": model.config.ridge_penalty,
        "maximum_coefficient_error_bound": str(maximum_bound),
        "maximum_exact_linear_predictor_error_bound": str(linear_bound),
        "target_feature_offsets_hex": [float(value).hex() for value in target_weights],
        "coefficient_axes": len(claims),
        "matrix_scale": matrix_scale,
        "represented_design_hex": [
            [float(value).hex() for value in row] for row in design
        ],
        "certificates": [
            {
                "taxon": taxon,
                "response_hex": [float(centered[i, j]).hex() for i in range(2)],
                "claim": claim,
                "absolute_error_bound": str(
                    Fraction(claim["maximum"], claim["margin"] * claim["scale"])
                ),
            }
            for j, (taxon, claim) in enumerate(zip(model.taxa, claims, strict=True))
        ],
        "historical_model_sha256": old_fits[0]["model_sha256"],
        "historical_length_scale_km": old_fits[0]["length_scale_km"],
        "historical_status": "refused_different_fit_and_scale_provenance",
        "source_hashes": SOURCE_HASHES,
        "producer_sha256": PRODUCER_SHA,
        "model_source_sha256": model_digest,
        "model_source_epoch": model_epoch,
        "retained_model_source_sha256": MODEL_SHA,
        "model_source_identity_scope": "Non-atomic selected and imported source-file checks; already-loaded code is not independently attested.",
        "numpy_version": np.__version__,
        "python_version": sys.version.split()[0],
        "scope": "Exact rational equations for the binary64 design, centered responses and coefficients of this fresh training-only fit; source encoding, floating preprocessing, the host linear-bound arithmetic, nonlinear prediction error, historic fit and ecological accuracy are not proved.",
    }
