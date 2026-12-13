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
    retained_alternative,
    slope_certificate,
)
from bijux_pollenomics_dev.lra_validation.depth_slope_interval import (
    check_slope_interval,
)

REPORT_SHA = "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"
ROOT = Path(__file__).resolve().parents[4]


def _checker() -> Path:
    selected = os.environ.get("BIJUX_LRA_RATIONAL_BOUNDS_CHECKER")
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
    checker = _checker()
    first, excluded = retained_alternative(raw, REPORT_SHA, "neotoma:site:12")
    second, _ = retained_alternative(raw, REPORT_SHA, "neotoma:site:3009")
    assert len(first) == 131 and len(excluded) == 4 and len(second) == 28
    assert not check_slope_interval(first, checker)
    assert check_slope_interval(second, checker)
    assert check_slope_interval(tuple(reversed(second)), checker)


def test_negative_slope_only_ties_and_wrong_certificate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checker = _checker()
    negative_only = (
        Band("a", "a", Fraction(0), 5, 6),
        Band("b", "b", Fraction(1), 0, 1),
    )
    assert not check_slope_interval(negative_only, checker)
    flat = (Band("a", "a", Fraction(0), 1, 1), Band("b", "b", Fraction(1), 1, 1))
    assert check_slope_interval(flat, checker)
    with pytest.raises(ValueError, match="tied sample depths"):
        check_slope_interval(
            (negative_only[0], Band("b", "b", Fraction(0), 0, 1)), checker
        )
    pairs = [
        {
            "lowerNumerator": -6,
            "upperNumerator": -4,
            "depth": 1,
            "lowerScaled": -6,
            "upperScaled": -4,
        }
    ]
    request = {
        "pairs": pairs,
        "scale": 1,
        "maximum": 0,
        "minimum": -4,
        "compatible": True,
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert (result.returncode, result.stdout) == (1, b"rejected\n")
    request["compatible"] = False
    pairs[0]["lowerNumerator"] = -5
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert (result.returncode, result.stdout) == (1, b"rejected\n")
    from bijux_pollenomics_dev.lra_validation import depth_slope_interval

    original = slope_certificate(flat)
    monkeypatch.setattr(
        depth_slope_interval,
        "slope_certificate",
        lambda _: replace(original, upper=Fraction(1)),
    )
    with pytest.raises(ValueError, match="Consumer slope bounds differ"):
        check_slope_interval(flat, checker)
