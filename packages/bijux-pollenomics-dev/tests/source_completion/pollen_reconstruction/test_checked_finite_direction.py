"""Bind finite exact direction cases to the same-build Lean checker."""

from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any, TypedDict

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_ppe_direction import (
    classify_shared_ppe_direction,
)


class _Row(TypedDict):
    taxon: str
    first: int
    second: int
    weight: int


def _request(
    first: tuple[int, ...],
    second: tuple[int, ...],
    factors: tuple[Fraction, ...],
    ppe: tuple[Fraction, ...],
    focal_index: int = 0,
) -> tuple[dict[str, Any], tuple[Fraction, ...]]:
    axis = tuple(f"taxon-{i}" for i in range(len(first)))
    f = tuple(Fraction(n) for n in first)
    s = tuple(Fraction(n) for n in second)
    witness = classify_shared_ppe_direction(
        axis, f, s, factors, focal=axis[focal_index], second_taxa=axis
    )
    left = tuple(a / k for a, k in zip(f, factors, strict=True))
    right = tuple(b / k for b, k in zip(s, factors, strict=True))
    weights = tuple(1 / value for value in ppe)
    value_scale = math.lcm(*(value.denominator for value in (*left, *right)))
    weight_scale = math.lcm(*(value.denominator for value in weights))
    rows: list[_Row] = [
        {
            "taxon": name,
            "first": int(a * value_scale),
            "second": int(b * value_scale),
            "weight": int(w * weight_scale),
        }
        for name, a, b, w in zip(axis, left, right, weights, strict=True)
    ]
    for row, term in zip(rows, witness.cross_products, strict=True):
        assert (
            Fraction(
                rows[focal_index]["second"] * row["first"]
                - rows[focal_index]["first"] * row["second"],
                value_scale**2,
            )
            == term
        )
    return {
        "first_axis": list(axis),
        "second_axis": list(axis),
        "focal": axis[focal_index],
        "rows": rows,
    }, witness.cross_products


def test_finite_direction_checker_matches_exact_consumer() -> None:
    """Compare qualified finite signs; mixed cases remain unproved."""
    selected = os.environ.get("BIJUX_LRA_FINITE_DIRECTION_CHECKER")
    if selected is None:
        pytest.skip("Compiled finite direction checker was not selected")
    checker = Path(selected)

    def check(payload: object) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        return result.returncode, result.stdout

    factors = (Fraction(2), Fraction(3), Fraction(4))
    weights = (Fraction(1, 3), Fraction(7, 5), Fraction(5, 2))
    for first, second, classification in (
        ((1, 2, 2), (2, 1, 1), "strictly-increasing"),
        ((2, 1, 1), (1, 2, 2), "strictly-decreasing"),
        ((1, 2, 2), (2, 4, 4), "equal"),
        ((0, 1, 1), (1, 0, 0), "strictly-increasing"),
        ((1, 3, 1), (1, 1, 3), "parameter-dependent"),
    ):
        request, terms = _request(first, second, factors, weights)
        classified = classify_shared_ppe_direction(
            ("taxon-0", "taxon-1", "taxon-2"),
            tuple(map(Fraction, first)),
            tuple(map(Fraction, second)),
            factors,
            focal="taxon-0",
            second_taxa=("taxon-0", "taxon-1", "taxon-2"),
        )
        assert classified.classification == classification
        expected = {
            "strictly-increasing": (0, b"increasing\n"),
            "strictly-decreasing": (0, b"decreasing\n"),
            "equal": (0, b"equal\n"),
            "parameter-dependent": (2, b"unsupported-mixed\n"),
        }[classification]
        assert check(request) == expected
        if classification != "parameter-dependent":
            result = sum(
                (term / p for term, p in zip(terms, weights, strict=True)), Fraction()
            )
            assert (result > 0, result < 0, result == 0) == (
                classification == "strictly-increasing",
                classification == "strictly-decreasing",
                classification == "equal",
            )
    many_first = (1,) * 31
    many_second = (2,) + (1,) * 30
    many_factors = tuple(Fraction(1 + i % 5, 1 + i % 3) for i in range(31))
    many_ppe = tuple(Fraction(1 + i % 7, 1 + i % 4) for i in range(31))
    many, _ = _request(many_first, many_second, many_factors, many_ppe)
    assert check(many) == (0, b"increasing\n")

    assert check({"first_axis": [], "second_axis": [], "focal": "x", "rows": []}) == (
        1,
        b"rejected\n",
    )
    request, _ = _request((1, 2, 2), (2, 1, 1), factors, weights)
    broken = {**request, "rows": [{**row} for row in request["rows"]]}
    broken["rows"][1]["weight"] = 0
    assert check(broken) == (1, b"rejected\n")
    assert check({**request, "focal": "missing"}) == (1, b"rejected\n")
    assert check(
        {**request, "second_axis": list(reversed(request["second_axis"]))}
    ) == (1, b"rejected\n")
    assert check({**request, "first_axis": ["taxon-0", "taxon-0", "taxon-2"]}) == (
        1,
        b"rejected\n",
    )
    nonfirst, _ = _request((1, 2, 2), (2, 1, 1), factors, weights, focal_index=1)
    assert check(nonfirst) == (0, b"decreasing\n")
    assert check({"first_axis": [], "second_axis": [], "focal": True, "rows": []}) == (
        1,
        b"rejected\n",
    )


def test_finite_direction_checker_preserves_positive_common_scales() -> None:
    """The same checker classification survives independent exact integer scales."""
    selected = os.environ.get("BIJUX_LRA_FINITE_DIRECTION_CHECKER")
    if selected is None:
        pytest.skip("Compiled finite direction checker was not selected")
    checker = Path(selected)
    factors = (Fraction(2), Fraction(3), Fraction(4))
    ppe = (Fraction(1, 3), Fraction(7, 5), Fraction(5, 2))
    for first, second, expected in (
        ((1, 2, 2), (2, 1, 1), (0, b"increasing\n")),
        ((2, 1, 1), (1, 2, 2), (0, b"decreasing\n")),
        ((1, 2, 2), (2, 4, 4), (0, b"equal\n")),
        ((1, 3, 1), (1, 1, 3), (2, b"unsupported-mixed\n")),
    ):
        request, _ = _request(first, second, factors, ppe)
        accounts = [request]
        for value_scale, weight_scale in ((7, 11), (1, 13), (10**16 + 1, 1)):
            accounts.append(
                {
                    **request,
                    "rows": [
                        {
                            **row,
                            "first": value_scale * row["first"],
                            "second": value_scale * row["second"],
                            "weight": weight_scale * row["weight"],
                        }
                        for row in request["rows"]
                    ],
                }
            )
        for account in accounts:
            result = subprocess.run(
                [str(checker)],
                input=json.dumps(account).encode(),
                capture_output=True,
                timeout=15,
                check=False,
            )
            assert (result.returncode, result.stdout) == expected
        zero_weight = {
            **request,
            "rows": [{**row, "weight": 0} for row in request["rows"]],
        }
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(zero_weight).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (result.returncode, result.stdout) == (1, b"rejected\n")
