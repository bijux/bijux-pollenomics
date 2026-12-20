"""Check source-owned pine observations against conditional age windows."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic.dalmutladdo_local_pine import (
    compare,
    select_window,
    _positive_stomata,
)


def test_age_window_endpoints_and_ambiguity_are_explicit() -> None:
    """Point ages use one half-open window or refuse ambiguity."""
    first = {"younger_cal_bp": 0, "older_cal_bp_exclusive": 100}
    second = {"younger_cal_bp": 100, "older_cal_bp_exclusive": 200}
    assert select_window(99, [first, second]) is first
    assert select_window(100, [first, second]) is second
    with pytest.raises(ValueError, match="ambiguous or absent"):
        select_window(200, [first, second])
    with pytest.raises(ValueError, match="ambiguous or absent"):
        select_window(50, [first, first])
    with pytest.raises(ValueError, match="invalid"):
        select_window(float("nan"), [first])
    with pytest.raises(ValueError, match="invalid"):
        select_window(True, [first])


def test_retained_positive_observations_keep_source_and_panel_owners() -> None:
    """The retained positive records remain attached to their declared owners."""
    root = Path(__file__).resolve().parents[5]
    result = compare(root)
    assert result["matched_source_samples"] == 72
    assert result["positive_stomata_samples"] == 13
    assert result["samples_without_reported_positive_stomata"] == 59
    assert result["chronology_id"] == "neotoma:chronology:14989:11601"
    assert result["positive_stomata_by_point_window"] == {
        "3700.0": 1,
        "4200.0": 1,
        "5200.0": 2,
        "5700.0": 3,
        "6200.0": 3,
        "6700.0": 3,
    }
    rows = result["matches"]
    assert len({row["sample_id"] for row in rows}) == 13
    assert min(row["point_cal_bp"] for row in rows) == 4181
    assert max(row["point_cal_bp"] for row in rows) == 7199
    assert all(row["reported_stomata_count"] > 0 for row in rows)
    assert all(
        row["younger_cal_bp"] is None and row["older_cal_bp"] is None for row in rows
    )
    assert "not absence controls" in result["limits"]


def test_positive_stomata_require_exact_source_ownership() -> None:
    """Pollen or altered ownership cannot become a positive stomata record."""
    row = {
        "sample_id": "sample",
        "site_id": "neotoma:site:13388",
        "dataset_id": "neotoma:dataset:20034",
        "collection_unit_id": "neotoma:collection-unit:14989",
        "source_reported_name": "Pinus",
        "source_element": "stomate",
        "source_element_type": "stomate",
        "source_taxon_id": 385,
        "source_unit": "NISP",
        "source_value": 1,
    }
    samples: dict[str, dict[str, object]] = {"sample": {}}
    assert _positive_stomata([row], samples) == {"sample": row}
    with pytest.raises(ValueError, match="no positive"):
        _positive_stomata([{**row, "source_element": "pollen"}], samples)
    for change in (
        {"source_taxon_id": 999},
        {"source_value": True},
        {"dataset_id": "other"},
    ):
        with pytest.raises(ValueError, match="invalid or ambiguous"):
            _positive_stomata([{**row, **change}], samples)
    with pytest.raises(ValueError, match="invalid or ambiguous"):
        _positive_stomata([row, row], samples)
