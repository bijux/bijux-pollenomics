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
    for invalid in (
        {"d": 1, "x": 0, "y": 0, "h": 0, "g": 1},
        {"d": 0, "x": 0, "y": 0, "h": 0, "g": 0},
        {"d": 3, "x": 4, "y": 0, "h": 1, "g": 1},
    ):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(invalid).encode(),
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
