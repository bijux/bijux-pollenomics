"""Check source-pinned SE envelope decisions with a compiled Lean checker."""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.essd_reproduction.pft_covariance.rounding_sensitivity import (
    diagnostic,
)


def _requests(
    values: tuple[Fraction, Fraction, Fraction], epsilon: Fraction, decision: bool
) -> dict[str, object]:
    denominator = math.lcm(*(value.denominator for value in (*values, epsilon)))
    scaled = [
        value.numerator * (denominator // value.denominator)
        for value in (*values, epsilon)
    ]
    return {
        "a": scaled[0],
        "b": scaled[1],
        "c": scaled[2],
        "epsilon": scaled[3],
        "notExcluded": decision,
    }


def _check(executable: Path, requests: list[dict[str, object]]) -> list[bool]:
    result = subprocess.run(
        [str(executable)],
        input=json.dumps(requests).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail("Exact SE triangle checker failed")
    values = json.loads(result.stdout)
    if (
        not isinstance(values, list)
        or len(values) != len(requests)
        or any(type(value) is not bool for value in values)
    ):
        pytest.fail("Exact SE triangle checker returned invalid responses")
    return values


def test_retained_swedish_triangle_envelopes() -> None:
    selected = os.environ.get("BIJUX_LRA_SE_TRIANGLE_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean SE triangle checker was not selected")
    executable = Path(selected)
    account = diagnostic(Path.cwd())
    population = account["population"]
    if population != {
        "total": 650,
        "assessed": 567,
        "not_assessed": 83,
        "no_data": 82,
        "invalid": 1,
    }:
        pytest.fail("Source eligibility or roster differs")
    rows: list[dict[str, Any]] = account["assessed_rows"]
    if len({(row["grid_id"], row["window"]) for row in rows}) != 567:
        pytest.fail("Source owner identities differ")
    requests: list[dict[str, object]] = []
    actual_counts: Counter[tuple[Fraction, bool]] = Counter()
    for row in rows:
        literals = row["standard_error_literals_pp"]
        values = tuple(Fraction(literals[key]) for key in ("ET", "ST", "OL"))
        assert len(values) == 3
        minimum = Fraction(row["minimum_epsilon_pp"])
        requests.append(_requests(values, minimum, True))
        if minimum > 0:
            requests.append(_requests(values, minimum / 2, False))
        for threshold in account["thresholds"]:
            epsilon = Fraction(threshold["epsilon_pp"])
            not_excluded = minimum <= epsilon
            actual_counts[(epsilon, not_excluded)] += 1
            requests.append(_requests(values, epsilon, not_excluded))
    for threshold in account["thresholds"]:
        epsilon = Fraction(threshold["epsilon_pp"])
        if (actual_counts[epsilon, False], actual_counts[epsilon, True]) != (
            threshold["still_excluded"],
            threshold["not_excluded"],
        ):
            pytest.fail("Retained threshold totals differ")
    if (
        account["point_triangle_failures"] != actual_counts[Fraction(0), False]
        or account["point_triangle_failures"] != 341
    ):
        pytest.fail("Point exclusions differ")
    if not all(_check(executable, requests)):
        pytest.fail("Lean checker rejected a retained SE envelope decision")
    for request in requests[:3]:
        altered = dict(request)
        altered["notExcluded"] = not altered["notExcluded"]
        if _check(executable, [altered]) != [False]:
            pytest.fail("Lean checker accepted a flipped decision")
    controls: list[dict[str, object]] = [
        {"a": 0, "b": 0, "c": 0, "epsilon": 0, "notExcluded": True},
        {"a": 3, "b": 2, "c": 1, "epsilon": 0, "notExcluded": True},
        {"a": 10, "b": 4, "c": 3, "epsilon": 1, "notExcluded": True},
        {"a": -1, "b": 0, "c": 0, "epsilon": 0, "notExcluded": True},
        {"a": 0, "b": 0, "c": 0, "epsilon": -1, "notExcluded": True},
    ]
    if _check(executable, controls) != [True, True, True, False, False]:
        pytest.fail("SE triangle boundary controls differ")
