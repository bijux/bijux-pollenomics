"""Check source-bound pollen windows and explicit model refusals."""

from collections import Counter
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.land_use import (
    temporal,
    temporal_inventory,
)


def test_frozen_grid_windows_preserve_complete_and_missing_rows() -> None:
    root = Path(__file__).resolve().parents[5]
    data = temporal_inventory.build(root)
    rows = data["rows"]
    assert len(rows) == 650
    assert data["validation_design"]["requested_grid_windows"] == 650
    assert data["validation_design"]["verified_untouched_validation_rows"] == 0
    assert Counter(row["native_label_status"] for row in rows) == {
        "no_labels": 208,
        "complete_labels": 416,
        "partial_labels": 26,
    }
    matched = [row for row in rows if row["native_label_status"] == "complete_labels"]
    assert Counter(row["pollen_status"] for row in matched) == {
        "eligible": 400,
        "no_data": 15,
        "invalid": 1,
    }
    invalid = next(
        row for row in rows if (row["grid_id"], row["younger_bp"]) == ("1336", 350)
    )
    assert invalid["pollen_status"] == "invalid" and invalid["modeled_OL_percent"] == ""
    observed = next(
        row for row in rows if (row["grid_id"], row["younger_bp"]) == ("932", 100)
    )
    assert observed["modeled_OL_percent"] == "38.7963573175043"
    assert observed["native_integer_labels"] == 250
    assert "interval meaning and spatial aggregation" in observed["kk10_window_mean"]
    assert "unavailable" in observed["hyde_window_mean"]
    assert observed["kk10_ancestry"] == "unresolved"
    assert observed["hyde_ancestry"] == "unresolved"
    partial = next(
        row for row in rows if (row["grid_id"], row["younger_bp"]) == ("932", 7700)
    )
    assert partial["native_integer_labels"] == 301
    assert partial["native_label_status"] == "partial_labels"
    assert partial["missing_integer_labels"] == 199
    assert "only part" in partial["kk10_window_mean"]
    recent = next(
        row for row in rows if (row["grid_id"], row["younger_bp"]) == ("932", 0)
    )
    assert "no native integer labels" in recent["kk10_window_mean"]
    assert [row["annual_points"] for row in data["native_point_examples"]] == [250, 350]


def test_published_inventory_replays_from_owned_sources() -> None:
    root = Path(__file__).resolve().parents[5]
    output = (
        root
        / "reports/science/swedish-landscape-history/temporal-support/eligibility.json"
    )
    assert json.loads(output.read_text()) == temporal_inventory.build(root)


def test_stale_source_and_foreign_temporal_owner_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[5]
    with pytest.raises(ValueError, match="reviewed disjoint"):
        temporal_inventory.build(root, independent_validation=True)
    with monkeypatch.context() as patch:
        patch.setitem(
            temporal_inventory.PINS, temporal_inventory.HISTORY_RECEIPT, "0" * 64
        )
        with pytest.raises(ValueError, match="source identity"):
            temporal_inventory.build(root)
    with monkeypatch.context() as patch:
        patch.setattr(temporal, "__file__", str(root / "artifacts/foreign-temporal.py"))
        with pytest.raises(ValueError, match="owners differ"):
            temporal_inventory.build(root)
