"""Exercise the source-bound comparison and the maintained consumer."""

from copy import deepcopy
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison import (
    comparison,
    contract,
)

ROOT = Path(__file__).resolve().parents[6]


def test_conditional_case_retains_feasibility_and_signed_failure() -> None:
    """The higher background must not become a feasible signed solution."""
    report = comparison.build(ROOT)
    low = report["cases"]["conditional_low_background"]
    high = report["cases"]["conditional_high_background"]
    assert low["maintained"]["feasible"] is True
    assert high["maintained"]["feasible"] is False
    assert high["maintained"]["signed"][1] < 0
    assert high["maintained"]["projected"] == pytest.approx([1, 0])
    assert max(high["maximum_absolute_error"].values()) < 1e-12
    assert max(low["maximum_absolute_error"].values()) < 1e-12


@pytest.mark.parametrize("mutation", ["axis", "denominator"])
def test_comparison_refuses_changed_axis_or_denominator(mutation: str) -> None:
    """Mismatched labels and empty support are rejected before either solver."""
    data = deepcopy(contract.read_contract(ROOT))
    if mutation == "axis":
        data["target"]["taxa"].reverse()
    else:
        data["target"]["raw_local_panel_counts"] = [0, 0]
    with pytest.raises(ValueError):
        comparison.compare_case(data, "37/100")


def test_mixed_checkout_owner_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not combine a source contract with an imported foreign solver."""
    monkeypatch.setattr(comparison.reference, "__file__", "/foreign/reference.py")
    with pytest.raises(ValueError, match="owner"):
        comparison.build(ROOT)
