"""Check rational-slope interval existence against retained source bands."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.lra_validation.depth_chronology import (
    Band,
    check_affine_witness,
    retained_alternative,
    slope_certificate,
)
from bijux_pollenomics_dev.lra_validation.depth_slope_interval import (
    check_slope_interval,
)

REPORT_SHA = "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"
ROOT = Path(__file__).resolve().parents[4]


def _checker(selected: str | None) -> Path:
    if selected is None:
        pytest.skip("Compiled rational-bound checker was not selected")
    return Path(selected)


def test_retained_rational_slope_intervals() -> None:
    path = Path(
        os.environ.get(
            "BIJUX_DEPTH_CHRONOLOGY_REPORT",
            ROOT / "docs/report/propagation/source-first-observed/report.json",
        )
    )
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == REPORT_SHA
    checker = _checker(os.environ.get("BIJUX_LRA_RATIONAL_BOUNDS_CHECKER"))
    first, excluded = retained_alternative(raw, REPORT_SHA, "neotoma:site:12")
    second, _ = retained_alternative(raw, REPORT_SHA, "neotoma:site:3009")
    assert len(first) == 131 and len(excluded) == 4 and len(second) == 28
    assert not check_slope_interval(first, checker)
    assert check_slope_interval(second, checker)
    assert check_slope_interval(tuple(reversed(second)), checker)
    affine = os.environ.get("BIJUX_LRA_DEPTH_AFFINE_CHECKER")
    if affine is None:
        pytest.skip("Compiled affine checker was not selected")
    result = slope_certificate(second)
    assert result.lower == Fraction(299, 56) and result.upper == Fraction(1948, 245)
    assert result.lower_intercept is not None and result.upper_intercept is not None
    assert check_affine_witness(
        second, result.lower, result.lower_intercept, Path(affine)
    )
    assert check_affine_witness(
        second, result.upper, result.upper_intercept, Path(affine)
    )


def test_negative_slope_only_ties_and_wrong_certificate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_RATIONAL_BOUNDS_CHECKER"))
    negative_only = (
        Band("a", "a", Fraction(0), 5, 6),
        Band("b", "b", Fraction(1), 0, 1),
    )
    assert not check_slope_interval(negative_only, checker)
    flat = (Band("a", "a", Fraction(0), 1, 1), Band("b", "b", Fraction(1), 1, 1))
    assert check_slope_interval(flat, checker)
    interior_conflict = (
        Band("a", "a", Fraction(0), 0, 0),
        Band("b", "b", Fraction(1, 2), 100, 100),
        Band("c", "c", Fraction(1), 0, 0),
    )
    assert check_slope_interval((interior_conflict[0], interior_conflict[2]), checker)
    assert not check_slope_interval(interior_conflict, checker)
    with pytest.raises(ValueError, match="tied sample depths"):
        check_slope_interval(
            (negative_only[0], Band("b", "b", Fraction(0), 0, 1)), checker
        )
    rows = [
        {
            "depthNumerator": 0,
            "depthDenominator": 1,
            "depthScaled": 0,
            "lower": 5,
            "upper": 6,
        },
        {
            "depthNumerator": 1,
            "depthDenominator": 1,
            "depthScaled": 1,
            "lower": 0,
            "upper": 1,
        },
    ]
    request = {
        "rows": rows,
        "depthScale": 1,
        "scale": 1,
        "maximum": 0,
        "minimum": -4,
        "compatible": True,
    }

    def execute(payload: dict[str, object]) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
        return result.returncode, result.stdout

    assert execute(request) == (1, b"rejected\n")
    request["compatible"] = False
    assert execute(request) == (0, b"accepted\n")
    bad_depth = [dict(rows[0]), dict(rows[1], depthScaled=2)]
    assert execute({**request, "rows": bad_depth}) == (1, b"rejected\n")
    tied = [dict(rows[0]), dict(rows[1], depthNumerator=0, depthScaled=0)]
    assert execute({**request, "rows": tied}) == (1, b"rejected\n")
    assert execute({**request, "rows": [rows[0], rows[0]]}) == (1, b"rejected\n")
    inverted = [dict(rows[0], lower=7), rows[1]]
    assert execute({**request, "rows": inverted}) == (1, b"rejected\n")
    assert execute({**request, "rows": [rows[0]]}) == (1, b"rejected\n")
    omitted_pair_control = {
        "rows": [
            {
                "depthNumerator": 0,
                "depthDenominator": 1,
                "depthScaled": 0,
                "lower": 0,
                "upper": 0,
            },
            {
                "depthNumerator": 1,
                "depthDenominator": 1,
                "depthScaled": 1,
                "lower": 100,
                "upper": 100,
            },
            {
                "depthNumerator": 2,
                "depthDenominator": 1,
                "depthScaled": 2,
                "lower": 0,
                "upper": 0,
            },
        ],
        "depthScale": 1,
        "scale": 1,
        "maximum": 0,
        "minimum": 0,
        "compatible": True,
    }
    # The outer endpoints alone allow slope zero, but the middle row forbids it.
    assert execute(omitted_pair_control) == (1, b"rejected\n")
    too_many = [
        {
            "depthNumerator": i,
            "depthDenominator": 1,
            "depthScaled": i,
            "lower": 0,
            "upper": 0,
        }
        for i in range(142)
    ]
    assert execute({**request, "rows": too_many}) == (1, b"rejected\n")
    from bijux_pollenomics_dev.lra_validation import depth_slope_interval

    original = slope_certificate(flat)
    monkeypatch.setattr(
        depth_slope_interval,
        "slope_certificate",
        lambda _: replace(original, upper=Fraction(1)),
    )
    with pytest.raises(ValueError, match="Consumer slope bounds differ"):
        check_slope_interval(flat, checker)
    monkeypatch.setattr(
        depth_slope_interval,
        "slope_certificate",
        lambda _: replace(original, lower_intercept=Fraction(999)),
    )
    with pytest.raises(ValueError, match="endpoint intercept"):
        check_slope_interval(flat, checker)
