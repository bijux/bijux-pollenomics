"""Check exact closed-cover responses against the governed Lean executable."""

from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    closed_cover,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.closed_cover import (
    checked_equivalent_cover,
    retained_shares,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = (
    ROOT
    / "reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/receiver-angle-moments-result.json"
)
SHA = "79aabe3fb9f63d0bfeaf899fa65682be32ac31ab872a8989ec7f2eefaf657d4f"


def test_checked_closed_cover(monkeypatch: pytest.MonkeyPatch) -> None:
    executable = os.environ.get("BIJUX_LRA_CLOSED_COVER_CHECKER")
    if executable is None:
        pytest.skip("governed closed-cover checker was not selected")
    checker = Path(executable)
    boxes = retained_shares(SOURCE.read_bytes(), SHA)
    h = (boxes[("BOKE", "Betula")].lower + boxes[("BOKE", "Betula")].upper) / 2
    g = (boxes[("BOKE", "Ulmus")].lower + boxes[("BOKE", "Ulmus")].upper) / 2
    # Midpoints are illustrative values inside source enclosures, not attained coefficients.
    for h0, g0 in ((h, g), (g, h), (h, h)):
        for x, y in ((F(0), F(0)), (F(1), F(1)), (F(1, 4), F(2, 3)), (F(1), F(0))):
            value, weight = checked_equivalent_cover(x, y, h0, g0, checker)
            assert value == y + weight * (x - y)
            assert min(h0, g0) <= weight <= max(h0, g0)
    valid_fractions = {
        "cover_num": 7,
        "cover_den": 17,
        "weight_num": 8,
        "weight_den": 17,
    }
    for invalid in (
        {"d": 1, "x": 0, "y": 0, "h": 0, "g": 1},
        {"d": 0, "x": 0, "y": 0, "h": 0, "g": 0},
        {"d": 3, "x": 4, "y": 0, "h": 1, "g": 1},
    ):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(valid_fractions | invalid).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"
    monkeypatch.setattr(closed_cover, "equivalent_cover", lambda *_: (F(0), F(0)))
    with pytest.raises(ValueError, match="differs"):
        checked_equivalent_cover(F(1), F(0), F(1, 3), F(2, 3), checker)

    monkeypatch.undo()
    with pytest.raises(ValueError, match="strictly inside"):
        checked_equivalent_cover(F(1), F(0), F(0), F(2, 3), checker)
    for malformed in (b"{", b"[]", b"{}"):
        result = subprocess.run(
            [str(checker)], input=malformed, capture_output=True, check=False
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"


def test_checked_distinct_cover_approaches() -> None:
    executable = os.environ.get("BIJUX_LRA_CLOSED_COVER_CHECKER")
    if executable is None:
        pytest.skip("governed closed-cover checker was not selected")
    checker = Path(executable)
    boxes = retained_shares(SOURCE.read_bytes(), SHA)
    for core in ("BOKE", "BUS", "SOLSOE83"):
        hbox, gbox = boxes[(core, "Betula")], boxes[(core, "Ulmus")]
        h = (hbox.lower + hbox.upper) / 2
        g = (gbox.lower + gbox.upper) / 2
        assert h < g
        midpoint = (h + g) / 2
        for n in (2, 7, 10000):
            low_cover, low_weight = checked_equivalent_cover(
                F(1, n), F(0), h, g, checker
            )
            high_cover, high_weight = checked_equivalent_cover(
                F(1), F(n - 1, n), h, g, checker
            )
            assert low_cover == low_weight / n
            assert high_cover == F(n - 1, n) + high_weight / n
            assert 0 < low_weight - h <= F(1, n)
            assert 0 < g - high_weight <= F(1, n)
            assert abs(low_weight - midpoint) <= (g - h) / 2
            assert abs(high_weight - midpoint) <= (g - h) / 2
            if n == 10000:
                assert max(abs(low_weight - h), abs(high_weight - h)) > (g - h) / 2


def test_checker_refuses_changed_output_fractions() -> None:
    executable = os.environ.get("BIJUX_LRA_CLOSED_COVER_CHECKER")
    if executable is None:
        pytest.skip("governed closed-cover checker was not selected")
    request = {
        "d": 6,
        "x": 3,
        "y": 2,
        "h": 2,
        "g": 4,
        "cover_num": 7,
        "cover_den": 17,
        "weight_num": 8,
        "weight_den": 17,
    }

    def call(payload: dict[str, int]) -> tuple[int, bytes]:
        result = subprocess.run(
            [executable],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
        )
        return result.returncode, result.stdout

    assert call(request) == (0, b"accepted\n")
    for changed in (
        {"cover_num": 8},
        {"cover_den": 0},
        {"weight_num": 7},
        {"weight_den": -17},
        {"x": 4},
    ):
        status, output = call(request | changed)
        assert status != 0 and output == b"rejected\n"


def test_checked_rational_minimax_witnesses() -> None:
    executable = os.environ.get("BIJUX_LRA_CLOSED_COVER_CHECKER")
    if executable is None:
        pytest.skip("governed closed-cover checker was not selected")
    checker = Path(executable)
    q, p, r = 20, 3, 15
    h, g = F(p, q), F(r, q)
    for numerator, denominator in ((1, 2), (1, 50), (7, 3)):
        n = denominator + 1
        _, lower = checked_equivalent_cover(F(1, n), F(0), h, g, checker)
        _, upper = checked_equivalent_cover(F(1), F(n - 1, n), h, g, checker)
        assert 0 <= lower - h < F(numerator, denominator)
        assert 0 <= g - upper < F(numerator, denominator)
    n = q + 1
    _, lower = checked_equivalent_cover(F(1, n), F(0), h, g, checker)
    _, upper = checked_equivalent_cover(F(1), F(n - 1, n), h, g, checker)
    radius = F(5, q)
    assert radius < (g - h) / 2
    for center in (F(4, q), F(9, q), F(14, q)):
        assert max(abs(center - lower), abs(center - upper)) > radius
