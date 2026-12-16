"""Test a declared categorical model without inferring source ecology."""

from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.categorical_effort import (
    checked_model,
)

ROOT = Path(__file__).resolve().parents[4]


def _fraction(value: dict[str, int]) -> Fraction:
    return Fraction(value["numerator"], value["denominator"])


def test_exact_model_matches_enumerated_categorical_draws() -> None:
    """Enumerate small independent draws, including zero and degenerate weights."""
    selected = os.environ.get("BIJUX_LRA_POLLEN_CATEGORICAL_CHECKER")
    if selected is None:
        pytest.skip("Compiled categorical checker not selected")
    for total, first, second in ((3, 1, 1), (3, 0, 1), (2, 1, 1)):
        for draws, samples in product(range(3), repeat=2):
            result = checked_model(
                total=total,
                first=first,
                second=second,
                draws=draws,
                samples=samples,
                checker=Path(selected),
            )
            outcomes = list(product(range(total), repeat=draws * samples))
            same_any = pooled_only = 0
            for outcome in outcomes:
                groups = [outcome[i * draws : (i + 1) * draws] for i in range(samples)]
                a = [any(value < first for value in group) for group in groups]
                b = [
                    any(first <= value < first + second for value in group)
                    for group in groups
                ]
                same = any(x and y for x, y in zip(a, b, strict=True))
                same_any += same
                pooled_only += any(a) and any(b) and not same
            assert _fraction(result["any_same_sample_joint"]) == Fraction(
                same_any, len(outcomes)
            )
            assert _fraction(result["pooled_only"]) == Fraction(
                pooled_only, len(outcomes)
            )
            one = list(product(range(total), repeat=draws))
            a = [any(value < first for value in group) for group in one]
            b = [
                any(first <= value < first + second for value in group) for group in one
            ]
            joint = Fraction(sum(x and y for x, y in zip(a, b, strict=True)), len(one))
            covariance = joint - Fraction(sum(a), len(one)) * Fraction(sum(b), len(one))
            assert _fraction(result["same_sample_joint"]) == joint
            assert _fraction(result["same_sample_covariance"]) == covariance <= 0


def test_categorical_checker_refuses_invalid_and_changed_claims() -> None:
    """Keep malformed, unsupported and mathematically altered claims distinct."""
    selected = os.environ.get("BIJUX_LRA_POLLEN_CATEGORICAL_CHECKER")
    if selected is None:
        pytest.skip("Compiled categorical checker not selected")
    claim: dict[str, Any] = {
        "total": 3,
        "first": 1,
        "second": 1,
        "draws": 1,
        "samples": 2,
        "jointNumerator": 0,
        "covariance": -1,
        "anyJointNumerator": 0,
        "pooledOnlyNumerator": 2,
        "denominator": 9,
    }

    def run(value: dict[str, Any]) -> tuple[int, bytes]:
        result = subprocess.run(
            [selected],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        return result.returncode, result.stdout

    assert run(claim) == (0, b"categorical-accepted\n")
    for field, value in (
        ("total", 0),
        ("first", 3),
        ("jointNumerator", 1),
        ("covariance", 0),
        ("pooledOnlyNumerator", 1),
        ("anyJointNumerator", 1),
        ("samples", True),
        ("denominator", 8),
    ):
        assert run({**claim, field: value}) == (1, b"rejected\n")
    assert run({**claim, "draws": 601}) == (2, b"unsupported\n")
    assert run({**claim, "total": 1001}) == (2, b"unsupported\n")
    assert run({**claim, "draws": 600, "samples": 3}) == (2, b"unsupported\n")
    boundary = checked_model(
        total=3, first=1, second=1, draws=600, samples=2, checker=Path(selected)
    )
    assert boundary["parameters"]["draws_per_sample"] == 600
    for kwargs in ({"total": 0}, {"first": True}, {"first": 3}, {"draws": 601}):
        params: dict[str, Any] = {
            "total": 3,
            "first": 1,
            "second": 1,
            "draws": 1,
            "samples": 2,
            "checker": Path(selected),
        }
        with pytest.raises(ValueError):
            checked_model(**(params | kwargs))


def test_retained_source_cli_keeps_model_and_witnesses_separate() -> None:
    """Bind the declared sample count while keeping model and source independent."""
    model = os.environ.get("BIJUX_LRA_POLLEN_CATEGORICAL_CHECKER")
    pair = os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER")
    completion = os.environ.get("BIJUX_LRA_POLLEN_MISSING_COMPLETION_CHECKER")
    if model is None or pair is None or completion is None:
        pytest.skip("All three compiled pollen checkers are required")
    args = [
        sys.executable,
        "-m",
        "bijux_pollenomics_dev.source_completion.neotoma.swedish_codetection",
        str(ROOT),
        "--checker",
        pair,
        "--completion-checker",
        completion,
        "--dataset",
        "54001",
        "--bin",
        "1",
        "--frequency-taxa",
        "391",
        "3727",
        "--model-weights",
        "3",
        "1",
        "1",
        "--model-draws",
        "1",
        "--model-samples",
        "5",
        "--model-checker",
        model,
    ]
    result = subprocess.run(args, capture_output=True, check=False, timeout=60)
    assert result.returncode == 0, result.stderr.decode()
    report = json.loads(result.stdout)
    direct = checked_model(
        total=3, first=1, second=1, draws=1, samples=5, checker=Path(model)
    )
    assert report["hypothetical_model"] == {"taxa": [391, 3727], **direct}
    assert (
        report["frequency_query"]["denominator"]
        == report["hypothetical_model"]["parameters"]["samples"]
        == 5
    )
    assert report["frequency_query"]["minimum"] == 0
    assert report["hypothetical_model"]["same_sample_joint"]["numerator"] == 0
    assert "not observed zeros" in report["frequency_query"]["scope"]
    assert (
        "no inference from native observations" in report["hypothetical_model"]["scope"]
    )
