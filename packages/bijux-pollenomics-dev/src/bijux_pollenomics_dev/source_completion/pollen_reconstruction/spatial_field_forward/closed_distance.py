"""Unit-bounded scores on a versioned, closed two-taxon probability axis."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any

from . import scoring
from .radial_envelope import Bounds, hellinger_at, normalized, rational
from .sources import require

PROFILE = "closed-two-taxon-distance.v1"
# Correctly rounded binary64 fractions of a closed pair have a total conversion
# error of at most half an ulp at one. A larger discrepancy can be a source or
# algorithm error and is not removed by rescaling.
CLOSURE_TOLERANCE = Fraction(1, 1 << 53)


def close_pair(values: list[float]) -> tuple[Fraction, Fraction]:
    """Return the first exactly closed fraction and the signed raw mass error."""
    require(len(values) == 2, "Two fractions required by the distance profile")
    first, second = (rational(value) for value in values)
    require(0 <= first <= 1 and 0 <= second <= 1, "Fractions outside [0, 1]")
    mass = first + second
    residual = mass - 1
    require(
        abs(residual) <= CLOSURE_TOLERANCE,
        f"Composition mass differs from one; exact signed residual {residual}",
    )
    return first / mass, residual


def _display_range(interval: Bounds) -> list[float]:
    result = list(map(float, interval))
    for index, direction in enumerate((-math.inf, math.inf)):
        exact = interval[index]
        rounded = Fraction(result[index])
        if (index == 0 and rounded > exact) or (index == 1 and rounded < exact):
            result[index] = math.nextafter(result[index], direction)
    return result


def _hellinger(first: Fraction, observation: Fraction) -> float:
    diff = first - observation
    if not diff:
        return 0.0
    values = []
    for p, q in ((first, observation), (1 - first, 1 - observation)):
        denominator = math.sqrt(float(p)) + math.sqrt(float(q))
        # Divide before converting to binary64 to preserve a small difference.
        values.append(float(diff / Fraction(denominator)))
    return math.hypot(*values) / math.sqrt(2)


def score(
    predicted: list[float], observed: list[float], raw_bounds: list[list[float]]
) -> dict[str, Any]:
    """Score closed points and enclose the closure of the supplied raw box."""
    prediction, prediction_residual = close_pair(predicted)
    observation, observation_residual = close_pair(observed)
    require(
        len(raw_bounds) == 2 and all(len(bound) == 2 for bound in raw_bounds),
        "Two bounded fractions required",
    )
    first, second = [(rational(bound[0]), rational(bound[1])) for bound in raw_bounds]
    require(
        all(0 <= left <= right <= 1 for left, right in (first, second)),
        "Invalid bounded fraction",
    )
    lo, hi = normalized((first, second))
    require(lo <= prediction <= hi, "Closed prediction outside its supplied bounds")
    nearest = min(hi, max(lo, observation))
    variation = float(abs(prediction - observation))
    variation_bounds = _display_range(
        (abs(nearest - observation), max(abs(lo - observation), abs(hi - observation)))
    )
    observed_pair = observation, 1 - observation
    hellinger = _hellinger(prediction, observation)
    # On a closed pair Hellinger increases away from the observed fraction.
    # The unit bound is an independent exact bound on the range, not a score cap.
    lower = hellinger_at(nearest, observed_pair)[0]
    upper = min(Fraction(1), max(hellinger_at(p, observed_pair)[1] for p in (lo, hi)))
    # The range also records the legitimate binary64 estimate at the checked
    # point, whose evaluation includes rounded square roots and a norm.
    require(0 <= hellinger <= 1, "Hellinger estimate outside [0, 1]")
    represented = Fraction(hellinger)
    hellinger_bounds = _display_range(
        (min(lower, represented), max(upper, represented))
    )
    return {
        "distance_profile": PROFILE,
        "prediction_raw_mass_residual": str(prediction_residual),
        "observation_raw_mass_residual": str(observation_residual),
        "mean_absolute_fraction_error": variation,
        "total_variation": variation,
        "hellinger_distance": hellinger,
        "numerical_ranges": {
            "mean_absolute_fraction_error": variation_bounds,
            "total_variation": variation_bounds.copy(),
            "hellinger_distance": hellinger_bounds,
        },
    }


def score_checked_freeze(
    path: Path, observations: list[dict[str, Any]], profile: dict[str, str]
) -> dict[str, Any]:
    """Reuse frozen input admission before evaluating the current distance policy."""
    body = path.read_bytes()
    admitted = scoring.score_frozen(
        path, observations, expected_forward_profile=profile
    )
    require(
        admitted["prediction_file"]["sha256"] == sha256(body).hexdigest(),
        "Prediction freeze changed during checked distance admission",
    )
    packet = json.loads(body)
    bounds = {
        (context["context_id"], family): prediction["prediction_bounds"]
        for context in packet["contexts"]
        for family, prediction in context["families"].items()
        if prediction["status"] == "predicted"
    }
    rows = [
        row
        | score(
            row["predicted_fraction"],
            row["observed_fraction"],
            bounds[(row["context_id"], row["family"])],
        )
        if row["status"] == "scored"
        else row
        for row in admitted["scores"]
    ]
    return admitted | {
        "distance_profile": PROFILE,
        "scores": rows,
        "summaries": scoring.summarize(
            rows, sorted({row["core"] for row in observations})
        ),
    }
