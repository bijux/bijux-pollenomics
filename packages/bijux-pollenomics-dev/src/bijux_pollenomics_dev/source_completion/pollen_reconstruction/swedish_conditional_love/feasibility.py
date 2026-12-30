"""Verify count-domain feasibility and the represented homogeneous fit gap."""

from fractions import Fraction
import hashlib
import json
from math import ceil, floor
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics_lra.reconstruction.likelihood.homogeneous_likelihood import (
    fit_homogeneous_likelihood,
    homogeneous_vertices,
)

_SOURCE = (
    "docs/report/pollen-reconstruction/swedish-conditional-love/identifiability.json"
)
_SHA256 = "2541362623d0428ccddd51a9ba4cc6293316c553f02c623d1124ebf768cdff2f"
Pair = tuple[Fraction, Fraction]
Matrix = tuple[Pair, Pair]


def count_bounds(
    total: int, local: Pair, unit_background: Pair, ratio: Fraction
) -> tuple[int, int]:
    """Return the integer counts attainable under the fixed positive response.

    The first-taxon pollen share increases continuously with first-taxon
    cover. Differentiating leaves a positive numerator from the product
    of the two local responses and the nonnegative background terms.
    Therefore endpoint shares at cover 0 and 1 give the full range.
    """
    if (
        type(total) is not int
        or total <= 0
        or ratio < 0
        or min(local) <= 0
        or min(unit_background) < 0
    ):
        raise ValueError("Expected positive effort and fixed nonnegative deposition")
    a, b = local
    first, second = (ratio * x for x in unit_background)
    background = first + second
    return ceil(total * first / (b + background)), floor(
        total * (a + first) / (a + background)
    )


def represented_gap(
    vertices: Matrix, mixture: Pair, observations: Pair, *, require_simplex: bool
) -> Fraction:
    """Recompute the first-order gap with exact rational gradients.

    For normalized positive vertices V and a mixture m on the simplex,
    the negative log objective is convex in m. Its first-order support
    plane implies f(m) - inf f ≤ m·g - min_j g_j. Zero observation
    weights contribute zero. With nonclosing represented vectors the
    same weighted expression is a diagnostic, and simplex certification
    requires a separately stated normalized problem.
    """
    if (
        any(value <= 0 for row in vertices for value in row)
        or min(mixture) < 0
        or min(observations) < 0
        or not sum(mixture)
        or not sum(observations)
    ):
        raise ValueError(
            "Expected positive predictions and nonnegative effort and mixture"
        )
    if require_simplex and (
        sum(mixture) != 1
        or sum(observations) != 1
        or any(sum(column) != 1 for column in zip(*vertices, strict=True))
    ):
        raise ValueError("Exact simplex premises are not satisfied")
    predictions = [
        sum((x * m for x, m in zip(row, mixture, strict=True)), Fraction())
        for row in vertices
    ]
    gradient = tuple(
        -sum(
            (
                v * q / p
                for v, q, p in zip(column, observations, predictions, strict=True)
            ),
            Fraction(),
        )
        for column in zip(*vertices, strict=True)
    )
    return sum(
        (m * (g - min(gradient)) for m, g in zip(mixture, gradient, strict=True)),
        Fraction(),
    )


def _closed(values: Pair) -> Pair:
    x, y = values
    return x / (x + y), y / (x + y)


def replay(repository: Path) -> dict[str, Any]:
    """Reopen the exact Bökesjön family and fit its half-background case."""
    raw = (repository / _SOURCE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != _SHA256:
        raise ValueError("Retained Bökesjön conditional LOVE report differs")
    source = json.loads(raw)
    family = source["conditional_family"]
    counts = source["support"]["local_panel_counts"]
    if source["support"]["literal_axis"] != ["Betula", "Poaceae"] or counts != [
        623,
        84,
    ]:
        raise ValueError("Retained chronology and observed count axis differ")
    a, b = map(Fraction, family["local_response"])
    x, y = map(Fraction, family["unit_background"])
    ratios = (Fraction(1, 2), Fraction(1), Fraction(2))
    ranges = {
        ratio: count_bounds(sum(counts), (a, b), (x, y), ratio) for ratio in ratios
    }
    fit = fit_homogeneous_likelihood(
        counts,
        family["local_response"],
        np.asarray(family["unit_background"]) * 0.5,
    )
    native, _ = homogeneous_vertices(
        family["local_response"], np.asarray(family["unit_background"]) * 0.5
    )
    v00, v01 = map(Fraction.from_float, map(float, native[0]))
    v10, v11 = map(Fraction.from_float, map(float, native[1]))
    mixture = (Fraction(float(fit.mixture[0])), Fraction(float(fit.mixture[1])))
    observed_b, observed_p = (
        Fraction.from_float(float(n / sum(counts))) for n in counts
    )
    diagnostic = represented_gap(
        ((v00, v01), (v10, v11)),
        mixture,
        (observed_b, observed_p),
        require_simplex=False,
    )
    c00, c10 = _closed((v00, v10))
    c01, c11 = _closed((v01, v11))
    projected = represented_gap(
        ((c00, c01), (c10, c11)),
        _closed(mixture),
        (Fraction(counts[0], sum(counts)), Fraction(counts[1], sum(counts))),
        require_simplex=True,
    )
    return {
        "source_sha256": _SHA256,
        "counts": counts,
        "ranges": ranges,
        "fit_converged": fit.converged,
        "reported_gap": fit.optimality_gap,
        "tolerance": fit.gap_tolerance,
        "represented_diagnostic": diagnostic,
        "mixture_closure_residual": sum(mixture, Fraction()) - 1,
        "vertex_closure_residuals": (v00 + v10 - 1, v01 + v11 - 1),
        "normalized_problem_gap": projected,
    }
