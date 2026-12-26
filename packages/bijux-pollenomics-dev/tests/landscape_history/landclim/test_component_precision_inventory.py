"""Account for all component rows without treating a refusal as a bound."""

from collections import Counter
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim import (
    component_precision as precision,
)
from bijux_pollenomics_dev.landscape_history.landclim import (
    component_precision_inventory as inventory,
)


def test_full_table_and_retained_inventory() -> None:
    root = Path(__file__).resolve().parents[5]
    result = inventory.build(root)
    assert len(result["rows"]) == 44
    assert Counter(row["rounding_status"] for row in result["rows"]) == {
        "certified_conditional_on_display_rule": 41,
        "source_unavailable": 3,
    }
    assert (
        sum(
            bool(row["rounding"] and row["rounding"].get("method"))
            for row in result["rows"]
        )
        == 10
    )
    assert all(
        row["rounding"] is None
        for row in result["rows"]
        if row["rounding_status"] != "certified_conditional_on_display_rule"
    )
    retained = root / precision.SOURCE / "precision-inventory.json"
    assert result == json.loads(retained.read_text())


def test_foreign_precision_owner_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    monkeypatch.setattr(precision, "__file__", str(root / "artifacts/other.py"))
    with pytest.raises(ValueError, match="selected checkout"):
        inventory.build(root)


def test_changed_table_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    real_hash = inventory._hash

    def changed(path: Path) -> str:
        return "changed" if path.name == "component-change.csv" else real_hash(path)

    monkeypatch.setattr(inventory, "_hash", changed)
    with pytest.raises(ValueError, match="source lock"):
        inventory.build(root)
