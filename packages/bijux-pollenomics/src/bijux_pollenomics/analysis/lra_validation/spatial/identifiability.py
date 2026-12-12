"""Linear data-support diagnostics, separate from ridge and physical identifiability."""

from __future__ import annotations

import json
from math import isfinite

from ..contracts import ValidationRefusal, manifest_sha256
from .configuration import SiteCoordinate, distance_km
from .model import FittedSpatialModel, _basis


def spatial_identifiability(
    model: FittedSpatialModel,
    *,
    target_group_id: str,
    coordinate: SiteCoordinate,
    support_id: str,
) -> dict[str, object]:
    """Report numerical centred-feature rank and target affine support only.

    An orthonormal contrast basis enforces the exact n - 1 dimension bound for
    mathematically centred represented features, rather than interpreting
    roundoff in the fitted mean as an additional independent observation. The
    fitted model still uses its recorded floating-point feature mean. The SVD
    tolerances are numerical heuristics, not certified error bounds. Positive
    ridge makes the augmented solve unique without making its original columns
    identifiable; no physical or ecological rank claim follows.
    """
    prediction = model.predict(
        target_group_id=target_group_id, coordinate=coordinate, support_id=support_id
    )
    import numpy as np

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
    target_features = np.asarray(
        [
            _basis(distance_km(coordinate, point), model.config.length_scale_km)
            for point in model.centres
        ]
    )
    # Helmert contrasts span the centred rows using only n - 1 rows. Building
    # them from pairwise differences avoids a rounded mean creating false rank.
    differences = features[1:] - features[0]
    counts = np.arange(1, len(features), dtype=np.float64)[:, None]
    previous_sums = np.vstack(
        (np.zeros((1, features.shape[1])), np.cumsum(differences[:-1], axis=0))
    )
    design = (previous_sums - counts * differences) / np.sqrt(counts * (counts + 1))
    target = target_features - features[0] - differences.sum(axis=0) / len(features)
    try:
        _, singular, right = np.linalg.svd(design, full_matrices=False)
    except np.linalg.LinAlgError as exc:
        raise ValidationRefusal("spatial_identifiability_unresolved", str(exc)) from exc
    tolerance = float(
        np.finfo(float).eps
        * max(features.shape)
        * max(
            float(np.max(np.abs(features))), float(singular[0]) if len(singular) else 0
        )
    )
    rank = int(np.sum(singular > tolerance))
    projected = right[:rank].T @ (right[:rank] @ target)
    residual = float(np.linalg.norm(target - projected))
    threshold = float(
        np.finfo(float).eps
        * max(features.shape)
        * max(1.0, float(np.linalg.norm(target)))
    )
    if not all(isfinite(x) for x in (*singular, residual, threshold)):
        raise ValidationRefusal(
            "spatial_identifiability_unresolved", "Nonfinite raw-design diagnostic"
        )
    fitted = json.loads(model.fit_manifest_json)
    payload: dict[str, object] = {
        "schema_version": "lra-spatial-linear-identifiability.v2",
        "centering_contract": "represented-feature-helmert-contrasts-v1",
        "model_sha256": model.model_sha256,
        "prediction_sha256": prediction.prediction_sha256,
        "unpenalized_feature_count": len(model.groups),
        "unpenalized_rank": rank,
        "raw_singular_values": [float(x) for x in singular],
        "raw_rank_tolerance": tolerance,
        "ridge_augmented_rank": fitted["solver"]["rank"],
        "ridge_regularized_nonunique_features": rank < len(model.groups),
        "target_row_span_residual": residual,
        "target_row_span_tolerance": threshold,
        "target_linear_function_in_training_row_span": residual <= threshold,
        "nearest_training_distance_km": prediction.nearest_training_distance_km,
        "scope": "Numerical affine support of represented feature rows using Helmert contrasts and heuristic floating-point tolerances. The fitted model uses its recorded rounded mean; this diagnostic is not an interval certificate, physical inverse identifiability, residual-process uncertainty, calibrated coverage or ecological validation.",
    }
    return {**payload, "diagnostic_sha256": manifest_sha256(payload)}
