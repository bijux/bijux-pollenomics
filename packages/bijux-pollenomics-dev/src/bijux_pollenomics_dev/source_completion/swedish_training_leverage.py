"""Two-donor CLR leverage diagnostic for the current fitted spatial consumer."""

from __future__ import annotations

from dataclasses import dataclass
import json
from math import exp, fsum, isfinite, log

from bijux_pollenomics.analysis.lra_validation.spatial.configuration import (
    SiteCoordinate,
    distance_km,
)
from bijux_pollenomics.analysis.lra_validation.spatial.model import (
    FittedSpatialModel,
    _basis,
)


@dataclass(frozen=True)
class TwoDonorLeverage:
    """Numerical diagnostic, with signed CLR weights and prediction residuals."""

    groups: tuple[str, str]
    weights: tuple[float, float]
    length_scale_km: float
    model_sha256: str
    prediction_sha256: str
    maximum_fraction_difference: float


def diagnose_two_donor_leverage(
    model: FittedSpatialModel, *, target_group_id: str, coordinate: SiteCoordinate
) -> TwoDonorLeverage:
    """Compare a two-row ridge identity to the actual model's prediction.

    In exact arithmetic with an unpenalized intercept, training feature-row
    difference d, target features x, training mean m and ridge lambda, the
    fitted CLR vector equals the mean CLR plus f times the two training CLR
    difference, where f = (x-m)·d / (2 lambda + d·d). This routine evaluates
    that identity in binary64 and reports its discrepancy; it does not bound
    rounding error, certify the geographic kernel or infer a scientific effect.
    Weights are CLR coefficients, not probabilities and need not be positive.
    """
    if len(model.groups) != 2 or len(model.centres) != 2:
        raise ValueError("Two distinct fitted training groups are required")
    prediction = model.predict(
        target_group_id=target_group_id,
        coordinate=coordinate,
        support_id=model.config.support_id,
    )
    payload = json.loads(model.fit_manifest_json)
    compositions = payload["training_compositions"]
    scale = model.config.length_scale_km
    ridge = model.config.ridge_penalty
    rows = tuple(
        tuple(_basis(distance_km(a, b), scale) for b in model.centres)
        for a in model.centres
    )
    differences = tuple(rows[0][i] - rows[1][i] for i in range(2))
    target = tuple(_basis(distance_km(coordinate, c), scale) for c in model.centres)
    feature_mean = tuple((rows[0][i] + rows[1][i]) / 2 for i in range(2))
    numerator = fsum((target[i] - feature_mean[i]) * differences[i] for i in range(2))
    denominator = 2 * ridge + fsum(value * value for value in differences)
    if not isfinite(numerator) or not isfinite(denominator) or denominator <= 0:
        raise ValueError("Two-donor represented leverage is numerically unresolved")
    contrast = numerator / denominator
    groups = (model.groups[0], model.groups[1])
    clrs = []
    for group in groups:
        logs = tuple(log(compositions[group][taxon]) for taxon in model.taxa)
        mean = fsum(logs) / len(logs)
        clrs.append(tuple(value - mean for value in logs))
    reconstructed = tuple(
        (clrs[0][index] + clrs[1][index]) / 2
        + contrast * (clrs[0][index] - clrs[1][index])
        for index in range(len(model.taxa))
    )
    raw = tuple(exp(value - max(reconstructed)) for value in reconstructed)
    total = fsum(raw)
    actual = dict(prediction.fractions)
    difference = max(
        abs(value / total - actual[taxon])
        for taxon, value in zip(model.taxa, raw, strict=True)
    )
    if not isfinite(difference):
        raise ValueError("Two-donor fraction difference is numerically unresolved")
    return TwoDonorLeverage(
        groups=groups,
        weights=(0.5 + contrast, 0.5 - contrast),
        length_scale_km=scale,
        model_sha256=model.model_sha256,
        prediction_sha256=prediction.prediction_sha256,
        maximum_fraction_difference=difference,
    )
