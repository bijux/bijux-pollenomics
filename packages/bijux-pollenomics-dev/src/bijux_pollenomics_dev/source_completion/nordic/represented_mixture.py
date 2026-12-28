"""Check represented baseline contributor mixtures against recorded outputs."""

from __future__ import annotations

from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess
from typing import Any

BASELINE_METHODS = frozenset(
    {"training_mean", "nearest_site", "inverse_distance_squared"}
)
_MAX_DONORS = 1024
_MAX_TAXA = 256


def require_closed_vector(values: object, axis: tuple[str, ...]) -> None:
    """Require each represented composition to close on its declared axis."""
    if not isinstance(values, dict) or set(values) != set(axis):
        raise ValueError("Nordic represented composition axis differs")
    numbers: list[float] = []
    for value in values.values():
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError("Nordic represented composition cell is outside [0, 1]")
        numbers.append(float(value))
    # This fixed allowance covers the bounded binary64 normalization and
    # reduction. It is independent of the caller's scalar mixture tolerance.
    if abs(math.fsum(numbers) - 1.0) > 1e-12:
        raise ValueError("Nordic represented composition vector does not close")


def _nonnegative(value: object, *, maximum: float | None = None) -> Fraction:
    if type(value) not in (int, float):
        raise ValueError("Represented mixture values must be finite numbers")
    assert isinstance(value, (int, float))
    try:
        number = float(value)
    except OverflowError as error:
        raise ValueError("Represented mixture value exceeds binary64") from error
    if (
        not math.isfinite(number)
        or number < 0
        or (maximum is not None and number > maximum)
    ):
        raise ValueError("Represented mixture value is outside its domain")
    if type(value) is int and int(number) != value:
        raise ValueError("Represented mixture integer loses precision")
    return Fraction.from_float(number)


def validate_tolerance(tolerance: Fraction) -> None:
    """Require a bounded, nonnegative exact tolerance even for empty accounts."""
    if (
        not isinstance(tolerance, Fraction)
        or tolerance < 0
        or max(tolerance.numerator.bit_length(), tolerance.denominator.bit_length())
        > 4096
    ):
        raise ValueError(
            "Represented mixture tolerance must be a bounded nonnegative fraction"
        )


def mixture_requests(
    prediction: dict[str, Any], tolerance: Fraction
) -> list[dict[str, object]]:
    """Build exact rational checks for one captured baseline prediction.

    The caller owns the prediction and source identities. The recorded floating
    denominator is represented exactly; it is not assumed to equal the exact
    sum of the recorded weights. Ridge is not admitted as a mixture.
    """
    validate_tolerance(tolerance)
    if prediction.get("method") not in BASELINE_METHODS:
        raise ValueError("Unsupported represented mixture method")
    axis = prediction.get("taxon_axis")
    values = prediction.get("prediction_fractions")
    section = prediction.get("baseline_contributors")
    if (
        not isinstance(axis, list)
        or not axis
        or len(axis) > _MAX_TAXA
        or any(not isinstance(taxon, str) or not taxon for taxon in axis)
        or len(set(axis)) != len(axis)
        or not isinstance(values, dict)
        or set(values) != set(axis)
        or not isinstance(section, dict)
        or not isinstance(section.get("contributors"), list)
        or not 0 < len(section["contributors"]) <= _MAX_DONORS
    ):
        raise ValueError("Represented mixture axes or contributors differ")
    donors = section["contributors"]
    ids = [item.get("group_id") if isinstance(item, dict) else None for item in donors]
    if any(not isinstance(item, str) or not item for item in ids) or len(
        set(ids)
    ) != len(ids):
        raise ValueError("Represented mixture group identities differ")
    training = prediction.get("training_group_ids")
    if (
        not isinstance(training, list)
        or any(not isinstance(group, str) or not group for group in training)
        or len(set(training)) != len(training)
        or not set(ids).issubset(training)
    ):
        raise ValueError("Represented mixture training group roster differs")
    weights = [_nonnegative(item.get("unnormalized_weight")) for item in donors]
    denominator = _nonnegative(section.get("weight_sum"))
    if denominator <= 0:
        raise ValueError("Represented mixture denominator must be positive")
    weight_scale = max(weight.denominator for weight in weights)
    requests: list[dict[str, object]] = []
    for taxon in axis:
        compositions = []
        for donor in donors:
            composition = donor.get("closed_composition")
            if not isinstance(composition, dict) or set(composition) != set(axis):
                raise ValueError("Represented mixture composition axis differs")
            compositions.append(_nonnegative(composition[taxon], maximum=1.0))
        result = _nonnegative(values[taxon], maximum=1.0)
        value_scale = max(value.denominator for value in compositions)
        requests.append(
            {
                "terms": [
                    {
                        "weight": weight.numerator
                        * (weight_scale // weight.denominator),
                        "value": value.numerator * (value_scale // value.denominator),
                    }
                    for weight, value in zip(weights, compositions, strict=True)
                ],
                "weightScale": weight_scale,
                "valueScale": value_scale,
                "denominatorNum": denominator.numerator,
                "denominatorDen": denominator.denominator,
                "resultNum": result.numerator,
                "resultDen": result.denominator,
                "toleranceNum": tolerance.numerator,
                "toleranceDen": tolerance.denominator,
            }
        )
    requests.append(
        {
            "terms": [
                {
                    "weight": weight.numerator * (weight_scale // weight.denominator),
                    "value": 1,
                }
                for weight in weights
            ],
            "weightScale": weight_scale,
            "valueScale": 1,
            "denominatorNum": denominator.numerator,
            "denominatorDen": denominator.denominator,
            "resultNum": 1,
            "resultDen": 1,
            "toleranceNum": tolerance.numerator,
            "toleranceDen": tolerance.denominator,
        }
    )
    return requests


def check_represented_mixtures(
    predictions: list[dict[str, Any]], checker: Path, *, tolerance: Fraction
) -> tuple[int, int]:
    """Check a selected prediction roster in bounded batches.

    The caller must select and authenticate the expected roster independently;
    this function checks every row supplied, not omitted rows or source identity.
    """
    if not predictions or len(predictions) > 100_000:
        raise ValueError("Represented mixture roster must be nonempty and bounded")
    identities = []
    for row in predictions:
        identity = (row.get("target_site_id"), row.get("bin_id"), row.get("method"))
        if (
            not isinstance(identity[0], str)
            or not identity[0]
            or type(identity[1]) is not int
            or identity[2] not in BASELINE_METHODS
        ):
            raise ValueError("Represented mixture prediction identity differs")
        identities.append(identity)
    if len(set(identities)) != len(identities):
        raise ValueError("Represented mixture prediction identity is duplicated")
    checked = 0
    for offset in range(0, len(predictions), 64):
        requests = [
            item
            for row in predictions[offset : offset + 64]
            for item in mixture_requests(row, tolerance)
        ]
        payload = json.dumps(requests, separators=(",", ":")).encode()
        if len(payload) > 16 * 1024 * 1024:
            raise ValueError("Represented mixture checker batch is too large")
        result = subprocess.run(
            [str(checker)], input=payload, capture_output=True, check=False, timeout=120
        )
        if result.returncode != 0 or result.stdout != b"accepted\n":
            raise ValueError("Represented mixture checker refused the supplied values")
        checked += len(requests)
    return len(predictions), checked
