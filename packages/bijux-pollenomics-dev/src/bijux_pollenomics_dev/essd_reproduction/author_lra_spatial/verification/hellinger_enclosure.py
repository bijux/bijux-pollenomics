"""Enclose retained square-root spatial predictors from represented values.

The check uses exact rational input/weight values and outward binary-lattice
square-root bounds. It does not establish exact closure or ecological truth.
"""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from typing import Any

INPUT_SHA = "46c94a3b55725f905ca1662af7559b3185928882659b04ea90ca8e2729da0152"
CANDIDATE_SHA = "35316256f24e70cdce366d9799df8d0f1411aab47a100b8c4ebb2b250850d8b1"
BITS = 128
CLOSURE_TOLERANCE = Fraction(1, 10**9)
OUTPUT_TOLERANCE = Fraction(1, 10**12)


def _number(value: object) -> Fraction:
    if type(value) is int:
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction.from_float(value)
    raise ValueError("Expected finite ordinary numeric input")


def _root(value: Fraction) -> tuple[Fraction, Fraction]:
    if value < 0:
        raise ValueError("Negative square-root input")
    scale = 1 << BITS
    numerator = value.numerator * scale * scale
    floor = math.isqrt(numerator // value.denominator)
    ceiling = floor if floor * floor * value.denominator == numerator else floor + 1
    return Fraction(floor, scale), Fraction(ceiling, scale)


def enclose(
    compositions: list[list[float]], weights: list[float]
) -> tuple[list[tuple[Fraction, Fraction]], int]:
    """Enclose normalized squared weighted roots without altering input rows."""
    if not compositions or len(compositions) != len(weights):
        raise ValueError("Nonempty matching predictor and weight axes required")
    width = len(compositions[0])
    if not width or any(len(row) != width for row in compositions):
        raise ValueError("Composition axes differ")
    w = [_number(value) for value in weights]
    if any(value < 0 for value in w) or sum(w, Fraction()) <= 0:
        raise ValueError("Nonnegative weights and positive total required")
    rows = [[_number(value) for value in row] for row in compositions]
    if any(value < 0 or value > 1 for row in rows for value in row):
        raise ValueError("Composition values must be within zero and one")
    sums = [sum(row, Fraction()) for row in rows]
    if any(abs(total - 1) > CLOSURE_TOLERANCE for total in sums):
        raise ValueError("Composition exceeds declared closure tolerance")
    roots = []
    for column in range(width):
        bounds = [_root(row[column]) for row in rows]
        roots.append(
            (
                sum(
                    (
                        weight * bound[0]
                        for weight, bound in zip(w, bounds, strict=True)
                    ),
                    Fraction(),
                ),
                sum(
                    (
                        weight * bound[1]
                        for weight, bound in zip(w, bounds, strict=True)
                    ),
                    Fraction(),
                ),
            )
        )
    denominator_low = sum((low * low for low, _ in roots), Fraction())
    denominator_high = sum((high * high for _, high in roots), Fraction())
    if denominator_low <= 0:
        raise ValueError("Square-root mean has no provable positive support")
    return [
        (low * low / denominator_high, high * high / denominator_low)
        for low, high in roots
    ], sum(total == 1 for total in sums)


def verify(inputs: dict[str, Any], candidates: list[dict[str, Any]]) -> dict[str, int]:
    """Check saved candidate axes, formula and exact represented closure counts."""
    taxa = inputs["taxa"]
    if (
        not isinstance(taxa, list)
        or not taxa
        or len(set(taxa)) != len(taxa)
        or any(
            type(name) is not str or not name or name != name.strip() for name in taxa
        )
        or inputs["support"]["taxa"] != taxa
    ):
        raise ValueError("Unique ordered taxa required")
    contexts = inputs["contexts"]
    if not contexts or not candidates:
        raise ValueError("Nonempty context and candidate populations required")
    lookup = {row["context_id"]: row for row in contexts}
    if len(lookup) != len(contexts):
        raise ValueError("Duplicate context identity")
    expected = {(key, scale) for key in lookup for scale in (20.0, 100.0)}
    observed = set()
    exact_rows = 0
    checked_rows = 0
    exact_weights = 0
    exact_outputs = 0
    for candidate in candidates:
        key = (candidate["context_id"], candidate["length_scale_km"])
        if key not in expected or key in observed or candidate["status"] != "predicted":
            raise ValueError("Candidate identity or status differs")
        observed.add(key)
        context = lookup[key[0]]
        if any(
            candidate[field] != context[field]
            for field in ("kind", "target", "outer_target", "scientific_refs")
        ):
            raise ValueError("Candidate context references differ")
        predictors = context["predictors"]
        groups = {row["group_id"]: row for row in predictors}
        weights = candidate["weights"]
        if len(groups) != len(predictors) or set(groups) != set(weights):
            raise ValueError("Predictor and weight identities differ")
        ordered = sorted(groups)
        compositions = [groups[group]["covers_by_ring"][1] for group in ordered]
        if any(len(row) != len(taxa) for row in compositions):
            raise ValueError("Predictor taxon axis differs")
        intervals, closed = enclose(compositions, [weights[group] for group in ordered])
        actual = [_number(value) for value in candidate["vegetation_fraction"]]
        if len(actual) != len(taxa) or any(value < 0 or value > 1 for value in actual):
            raise ValueError("Candidate output axis or domain differs")
        if any(
            (low > 0 and value == 0) or (high == 0 and value != 0)
            for value, (low, high) in zip(actual, intervals, strict=True)
        ):
            raise ValueError("Candidate changes proven zero support")
        if any(
            value < low - OUTPUT_TOLERANCE or value > high + OUTPUT_TOLERANCE
            for value, (low, high) in zip(actual, intervals, strict=True)
        ):
            raise ValueError("Candidate lies outside retained formula enclosure")
        exact_rows += closed
        checked_rows += len(compositions)
        exact_weights += sum((_number(v) for v in weights.values()), Fraction()) == 1
        exact_outputs += sum(actual, Fraction()) == 1
    if observed != expected:
        raise ValueError("Candidate population is incomplete")
    return {
        "contexts": len(lookup),
        "candidates": len(candidates),
        "checked_predictor_rows": checked_rows,
        "exactly_closed_predictor_rows": exact_rows,
        "exactly_closed_weight_vectors": exact_weights,
        "exactly_closed_outputs": exact_outputs,
    }


def verify_files(inputs_path: Path, candidates_path: Path) -> dict[str, int]:
    """Require the exact retained source objects before checking their content."""
    values = []
    for path, expected in ((inputs_path, INPUT_SHA), (candidates_path, CANDIDATE_SHA)):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Retained object must be a regular file")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Retained source identity differs")
        values.append(json.loads(raw))
    return verify(values[0], values[1])
