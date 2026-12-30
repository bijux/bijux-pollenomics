"""Exact tree-group direction over declared boxes of inverse response."""

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import hashlib
from itertools import combinations, product
import json
from pathlib import Path
from typing import Any

_SOURCE = (
    "reports/science/pollen-reconstruction/abborrtjarnen-ppe-dependence/result.json"
)
_SHA256 = "e0dfb337976c1daf46a6382e19d4a5ec7b588b1142f81a9c04a33d4eeffd29d4"
_AXIS = ("Betula", "Cyperaceae", "Juniperus communis", "Pinus sylvestris", "Poaceae")
_TREE = (0, 3)
_OTHER = (1, 2, 4)
Band = tuple[tuple[Fraction, Fraction], ...]


@dataclass(frozen=True, slots=True)
class DirectionBounds:
    """Extrema of the signed cross-product, with attaining shared profiles."""

    minimum: Fraction
    maximum: Fraction
    all_positive_profiles_increase: bool
    minimizing_profile: tuple[Fraction, ...]
    maximizing_profile: tuple[Fraction, ...]


def shared_direction(
    younger: dict[str, int],
    older: dict[str, int],
    inverse_response: dict[str, tuple[Fraction, Fraction]],
) -> DirectionBounds:
    """Bound the direction using every vertex of the same shared response box.

    Cross-multiplication removes the two positive cover denominators. The
    tree × non-tree polynomial is affine in each inverse response separately.
    Repeatedly interpolating between scalar endpoints expresses every interior
    value as a convex combination of vertex values. Both extrema are attained.
    Magnitudes refer to the cross-product, while signs refer to cover change.
    """
    if any(tuple(axis) != _AXIS for axis in (younger, older, inverse_response)):
        raise ValueError("Expected one identical ordered five-taxon panel")
    a, b = tuple(younger.values()), tuple(older.values())
    intervals: Band = tuple(inverse_response.values())
    if (
        any(type(v) is not int or v < 0 for v in (*a, *b))
        or not sum(a)
        or not sum(b)
        or any(
            type(x) is not Fraction or type(y) is not Fraction or not 0 < x <= y
            for x, y in intervals
        )
    ):
        raise ValueError(
            "Expected measured grain totals and exact positive inverse responses"
        )

    coefficients = {(i, j): b[i] * a[j] - a[i] * b[j] for i in _TREE for j in _OTHER}

    def cross(weights: tuple[Fraction, ...]) -> Fraction:
        return sum(
            (d * weights[i] * weights[j] for (i, j), d in coefficients.items()),
            Fraction(),
        )

    scored = [(cross(weights), weights) for weights in product(*intervals)]
    minimum, minimizing = min(scored)
    maximum, maximizing = max(scored)
    positive = min(coefficients.values()) >= 0 and max(coefficients.values()) > 0
    return DirectionBounds(minimum, maximum, positive, minimizing, maximizing)


def _minimum_independent_change(
    younger: dict[str, int],
    older: dict[str, int],
    weights: tuple[Fraction, ...],
    width: Fraction,
) -> Fraction:
    """Use the attained extreme profile in each independent window."""

    def tree_share(
        row: dict[str, int], tree_factor: Fraction, other_factor: Fraction
    ) -> Fraction:
        corrected = tuple(n * w for n, w in zip(row.values(), weights, strict=True))
        trees = tree_factor * sum((corrected[i] for i in _TREE), Fraction())
        others = other_factor * sum((corrected[i] for i in _OTHER), Fraction())
        return trees / (trees + others)

    return tree_share(older, 1 - width, 1 + width) - tree_share(
        younger, 1 + width, 1 - width
    )


def replay(repository: Path) -> dict[str, Any]:
    """Reconcile the published count vectors and four point-age window shares."""
    raw = (repository / _SOURCE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != _SHA256:
        raise ValueError("Retained Abborrtjärnen response report differs")
    source = json.loads(raw, parse_float=Decimal)
    if (
        tuple(source["taxon_axis"]) != _AXIS
        or tuple(p["name"] for p in source["parameters"]) != _AXIS
        or tuple(p["taxon"] for p in source["physical_response"]) != _AXIS
    ):
        raise ValueError("Retained ordered response axis differs")
    weights = tuple(
        1 / (Fraction(p["ppe"]) * Fraction(k["factor"]))
        for p, k in zip(source["parameters"], source["physical_response"], strict=True)
    )
    windows = source["windows"]
    if [w["window_id"] for w in windows] != [3, 4, 5, 9]:
        raise ValueError("Retained point-age windows differ")
    samples = [s for row in windows for s in row["sample_ids"]]
    if (
        len(set(samples)) != len(samples)
        or len(samples) != source["selected_sample_count"]
    ):
        raise ValueError("Retained sample roster differs")

    counts = {}
    for row in windows:
        n = row["pooled_panel_counts"]
        if sum(n) != row["panel_count_total"]:
            raise ValueError("Retained panel denominator differs")
        corrected = [w * v for w, v in zip(weights, n, strict=True)]
        total = sum(corrected, Fraction())
        if any(
            abs(x / total - Fraction(v)) > Fraction(1, 10**14)
            for x, v in zip(corrected, row["cover"], strict=True)
        ):
            raise ValueError("Retained fixed-response cover differs")
        counts[row["window_id"]] = dict(zip(_AXIS, n, strict=True))
    pairs, drift = {}, {}
    for younger, older in combinations(counts, 2):
        conditional = {}
        for half_width in (Fraction(1, 10), Fraction(1, 2)):
            box = dict(
                zip(
                    _AXIS,
                    ((w * (1 - half_width), w * (1 + half_width)) for w in weights),
                    strict=True,
                )
            )
            conditional[half_width] = shared_direction(
                counts[younger], counts[older], box
            )
        pairs[younger, older] = conditional
        drift[younger, older] = {
            width: _minimum_independent_change(
                counts[younger], counts[older], weights, width
            )
            for width in (Fraction(1, 100), Fraction(1, 20), Fraction(1, 10))
        }
    return {
        "source_sha256": _SHA256,
        "taxa": _AXIS,
        "sample_ids": samples,
        "pairs": pairs,
        "minimum_independent_change": drift,
    }
