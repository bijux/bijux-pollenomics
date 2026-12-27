"""Exercise the pinned upstream R equation without claiming independent ancestry."""

from fractions import Fraction
from pathlib import Path
import shutil
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison import (
    r_reference,
    reference,
)

ROOT = Path(__file__).resolve().parents[6]


def _case() -> dict[str, Any]:
    return {
        "target": {"taxa": ["Betula", "Poaceae"], "raw_local_panel_counts": [7, 3]},
        "response": {
            "ppe": [1.0, 1.0],
            "local_response": [2.0, 1.0],
            "unit_background": [0.1, 0.2],
        },
    }


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript unavailable")
@pytest.mark.parametrize("ratio", ["0", "10"])
def test_pinned_upstream_r_matches_synthetic_rational_case(ratio: str) -> None:
    actual = r_reference.execute(ROOT, _case(), ratio)
    assert actual["status"] == "evaluated"
    expected = cast(
        dict[str, Any], reference.solve([7, 3], [2.0, 1.0], [0.1, 0.2], ratio)
    )
    assert actual["feasible"] == expected["feasible"]
    for name in (
        "signed",
        "projected",
        "forward",
        "projected_forward",
        "residual",
        "projected_residual",
    ):
        assert actual["values"][name] == pytest.approx(
            [float(v) for v in expected[name]], abs=1e-12
        )
    assert isinstance(expected["signed"][0], Fraction)


def test_absent_r_is_an_explicit_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vars(r_reference)["shutil"], "which", lambda _: None)
    assert r_reference.execute(ROOT, _case(), "0") == {
        "status": "unavailable",
        "reason": "Rscript_not_found",
    }


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript unavailable")
def test_r_refuses_changed_taxon_axis() -> None:
    data = _case()
    data["target"]["taxa"].reverse()
    with pytest.raises(ValueError, match="taxon axis"):
        r_reference.execute(ROOT, data, "0")
