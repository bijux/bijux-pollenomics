"""Score already closed prediction bytes on the complete fixed observations."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
from sys import float_info
from typing import Any, cast

from bijux_pollenomics.analysis.lra_validation.metrics import hellinger_distance

from .sources import AXIS, FAMILIES, require

METRICS = ("mean_absolute_fraction_error", "total_variation", "hellinger_distance")


def metrics(predicted: list[float], observed: list[float]) -> dict[str, float]:
    """Use the maintained stable Hellinger convention on matched closed axes."""
    differences = [abs(p - o) for p, o in zip(predicted, observed, strict=True)]
    return {
        METRICS[0]: math.fsum(differences) / 2,
        METRICS[1]: math.fsum(differences) / 2,
        METRICS[2]: hellinger_distance(
            dict(zip(AXIS, predicted, strict=True)),
            dict(zip(AXIS, observed, strict=True)),
            arithmetic_profile="stable",
        ),
    }


def _require_binary64() -> None:
    """Refuse runtimes outside the declared binary64 rounding profile."""
    require(
        float_info.radix == 2 and float_info.mant_dig == 53 and float_info.rounds == 1,
        "Score enclosures require binary64 with round-to-nearest",
    )


def _fraction(value: float) -> Fraction:
    """Represent a finite binary64 input without another rounding."""
    return Fraction.from_float(value)


def _directed(value: Fraction, *, upper: bool) -> float:
    """Enclose an exact rational at the adjacent binary64 value."""
    rounded = float(value)
    represented = _fraction(rounded)
    if (upper and represented < value) or (not upper and represented > value):
        rounded = math.nextafter(rounded, math.inf if upper else -math.inf)
    return rounded


def _sqrt_bounds(value: float) -> tuple[float, float]:
    """Enclose the exact square root and the host square-root result."""
    root = math.sqrt(value)
    root_squared = _fraction(root) ** 2
    argument = _fraction(value)
    lower = math.nextafter(root, -math.inf) if root_squared > argument else root
    upper = math.nextafter(root, math.inf) if root_squared < argument else root
    require(
        _fraction(lower) ** 2 <= argument <= _fraction(upper) ** 2,
        "Square-root result exceeds the supported rounding envelope",
    )
    return lower, upper


def _bounded_mean(values: list[float], *, upper: bool) -> float:
    """Enclose exact averaging and the host fsum/division sequence.

    The extra representable step covers the documented possible double rounding
    of ``math.fsum`` before its separately rounded division.
    """
    total = sum((_fraction(value) for value in values), Fraction())
    rounded_sum = _directed(total, upper=upper)
    rounded_sum = math.nextafter(rounded_sum, math.inf if upper else -math.inf)
    return _directed(_fraction(rounded_sum) / len(values), upper=upper)


def metric_ranges(
    bounds: list[list[float]], observed: list[float]
) -> dict[str, list[float]]:
    """Enclose both supplied axes and the maintained binary64 score operations.

    Each axis varies independently, a conservative superset of the closed
    predictions. Arithmetic uses exact binary64 fractions and directed bounds;
    the norm includes the documented one-ulp ``math.hypot`` error. This does
    not certify the physical model or assert every pair is an admissible draw.
    """
    _require_binary64()
    require(
        len(bounds) == len(observed) == len(AXIS)
        and all(
            len(interval) == 2
            and all(math.isfinite(value) for value in interval)
            and 0 <= interval[0] <= interval[1] <= 1
            for interval in bounds
        )
        and all(math.isfinite(value) and 0 <= value <= 1 for value in observed),
        "Invalid frozen prediction range",
    )
    differences: list[tuple[float, float]] = []
    roots: list[tuple[float, float]] = []
    for (low, high), observation in zip(bounds, observed, strict=True):
        low_difference = abs(_fraction(low) - _fraction(observation))
        high_difference = abs(_fraction(high) - _fraction(observation))
        lower = (
            0.0
            if low <= observation <= high
            else _directed(min(low_difference, high_difference), upper=False)
        )
        upper = _directed(max(low_difference, high_difference), upper=True)
        differences.append((lower, upper))
        low_root = _sqrt_bounds(low)
        high_root = _sqrt_bounds(high)
        observation_root = _sqrt_bounds(observation)
        denominator_low = _directed(
            _fraction(low_root[0]) + _fraction(observation_root[0]), upper=False
        )
        denominator_high = _directed(
            _fraction(high_root[1]) + _fraction(observation_root[1]), upper=True
        )
        if denominator_high == 0:
            roots.append((0.0, 0.0))
        elif denominator_low == 0:
            # For unit inputs the quotient is bounded by two, including at
            # subnormal values; the zero denominator itself contributes zero.
            roots.append((0.0, 2.0))
        else:
            roots.append(
                (
                    _directed(
                        _fraction(lower) / _fraction(denominator_high), upper=False
                    ),
                    _directed(
                        _fraction(upper) / _fraction(denominator_low), upper=True
                    ),
                )
            )
    absolute = [
        max(0.0, _bounded_mean([item[end] for item in differences], upper=bool(end)))
        for end in range(2)
    ]
    sqrt_two = _sqrt_bounds(2.0)
    hellinger = []
    for end in range(2):
        direction = math.inf if end else -math.inf
        norm = math.hypot(*(item[end] for item in roots))
        # The host hypot result and the exact norm each differ by at most
        # one ulp; two steps bound both at an interval endpoint.
        norm = max(0.0, math.nextafter(math.nextafter(norm, direction), direction))
        divisor = sqrt_two[0] if end else sqrt_two[1]
        hellinger.append(
            _directed(_fraction(norm) / _fraction(divisor), upper=bool(end))
        )
    return {METRICS[0]: absolute, METRICS[1]: absolute.copy(), METRICS[2]: hellinger}


def averages(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Average the declared rows with directed score-range arithmetic."""
    _require_binary64()
    return {
        "metrics": {
            key: math.fsum(row[key] for row in rows) / len(rows) for key in METRICS
        },
        "numerical_ranges": {
            key: [
                max(
                    0.0,
                    _bounded_mean(
                        [row["numerical_ranges"][key][end] for row in rows],
                        upper=bool(end),
                    ),
                )
                for end in range(2)
            ]
            for key in METRICS
        },
    }


def summarize(scores: list[dict[str, Any]], core_ids: list[str]) -> dict[str, Any]:
    """Retain every family, and conservative non-joint aggregate enclosures."""
    families = []
    for family in FAMILIES:
        requested = [r for r in scores if r["family"] == family]
        if len(requested) != 18 or any(r["status"] != "scored" for r in requested):
            families.append(
                {
                    "family": family,
                    "status": "refused_incomplete_cohort",
                    "requested_contexts": 18,
                    "scored_contexts": sum(r["status"] == "scored" for r in requested),
                }
            )
            continue
        places = []
        for core in core_ids:
            rows = [r for r in requested if r["core"] == core]
            require(len(rows) == 6, "Place summary denominator differs")
            places.append({"core": core, **averages(rows)})
        aggregate_rows = [
            {**row["metrics"], "numerical_ranges": row["numerical_ranges"]}
            for row in places
        ]
        families.append(
            {
                "family": family,
                "status": "complete_cohort",
                "requested_contexts": 18,
                "scored_contexts": 18,
                "places": places,
                "equal_place": averages(aggregate_rows),
            }
        )
    comparisons = []
    for first, second in itertools.combinations(families, 2):
        row = {"first_family": first["family"], "second_family": second["family"]}
        if (
            first["status"] != "complete_cohort"
            or second["status"] != "complete_cohort"
        ):
            comparisons.append({**row, "status": "refused_incomplete_cohort"})
            continue
        differences = {}
        for key in METRICS:
            a, b = first["equal_place"], second["equal_place"]
            lower = math.nextafter(
                a["numerical_ranges"][key][0] - b["numerical_ranges"][key][1], -math.inf
            )
            upper = math.nextafter(
                a["numerical_ranges"][key][1] - b["numerical_ranges"][key][0], math.inf
            )
            differences[key] = {
                "point_difference": a["metrics"][key] - b["metrics"][key],
                "numerical_difference_range": [lower, upper],
                "resolution": "numerically_unresolved"
                if lower <= 0 <= upper
                else "separated_conditional_numerical_ranges",
            }
        comparisons.append(
            {**row, "status": "matched_complete_cohort", "metrics": differences}
        )
    return {"families": families, "pairwise": comparisons}


def score_frozen(
    path: Path,
    observations: list[dict[str, Any]],
    *,
    expected_forward_profile: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Open persisted prediction bytes before receiving observed proportions."""
    body = path.read_bytes()
    packet = json.loads(body)
    if expected_forward_profile is None:
        require(
            packet.get("schema_version") == "spatial-field-forward-predictions.v1"
            and "forward_profile" not in packet,
            "Legacy prediction schema or checked profile differs",
        )
    else:
        require(
            packet.get("schema_version") == "spatial-field-forward-predictions.v2"
            and packet.get("forward_profile") == expected_forward_profile,
            "Checked forward profile binding differs",
        )
    require(
        type(packet.get("axis")) is list and packet["axis"] == list(AXIS),
        "Frozen prediction taxon axis differs from scoring axis",
    )
    require(
        all(
            type(observation.get("projected_axis")) is list
            and observation["projected_axis"] == list(AXIS)
            for observation in observations
        ),
        "Observation projected taxon axis differs from scoring axis",
    )
    identity = {
        "path": path.name,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
    }
    indexed = {
        f"{r['core']}:{r['window'][0]}:{r['window'][1]}": r for r in observations
    }
    require(
        len(indexed) == len(observations) == len(packet["contexts"]) == 18,
        "Scoring observation/context population differs",
    )
    context_ids = [context["context_id"] for context in packet["contexts"]]
    require(
        len(set(context_ids)) == len(context_ids) and set(context_ids) == set(indexed),
        "Frozen prediction context identities differ",
    )
    scores = []
    for context in packet["contexts"]:
        observation = indexed[context["context_id"]]
        require(
            all(
                observation[key] == context["target"][key]
                for key in (
                    "core",
                    "site_id",
                    "dataset_id",
                    "collection_unit_id",
                )
            ),
            "Frozen prediction/observation owner differs",
        )
        require(
            list(observation["window"]) == context["target"]["window"],
            "Frozen prediction/observation window differs",
        )
        require(
            observation["sample_ids"] == context["target"]["sample_ids"],
            "Frozen prediction/observation support differs",
        )
        counts = observation.get("projected_counts")
        require(
            type(counts) is list and len(counts) == len(AXIS),
            "Projected count length differs from taxon axis",
        )
        projected_counts = cast(list[float], counts)
        observed = [n / sum(projected_counts) for n in projected_counts]
        for family in FAMILIES:
            prediction = context["families"][family]
            row = {
                "context_id": context["context_id"],
                "core": observation["core"],
                "window": observation["window"],
                "sample_ids": observation["sample_ids"],
                "family": family,
                "prediction_file_sha256": identity["sha256"],
                "observed_fraction": observed,
            }
            if prediction["status"] != "predicted":
                refusal = {
                    **row,
                    "status": "refused_prediction",
                    "reason": prediction["reason"],
                }
                if expected_forward_profile is not None:
                    code = prediction.get("reason_code")
                    require(
                        prediction["status"] == "refused_prediction"
                        and type(code) is str
                        and bool(code),
                        "Checked prediction refusal code differs",
                    )
                    refusal["reason_code"] = code
                scores.append(refusal)
                continue
            predicted = prediction["pollen_fraction"]
            require(
                len(predicted) == len(prediction["prediction_bounds"]) == len(AXIS)
                and all(
                    low <= value <= high
                    for value, (low, high) in zip(
                        predicted, prediction["prediction_bounds"], strict=True
                    )
                ),
                "Frozen prediction lies outside its supplied bounds",
            )
            scores.append(
                {
                    **row,
                    "status": "scored",
                    "predicted_fraction": predicted,
                    "signed_fraction_error": [
                        p - o for p, o in zip(predicted, observed, strict=True)
                    ],
                    **metrics(predicted, observed),
                    "numerical_ranges": metric_ranges(
                        prediction["prediction_bounds"], observed
                    ),
                }
            )
    require(len(scores) == 54, "Family outcome denominator differs")
    return {
        "prediction_file": identity,
        "scores": scores,
        "summaries": summarize(scores, sorted({r["core"] for r in observations})),
    }
