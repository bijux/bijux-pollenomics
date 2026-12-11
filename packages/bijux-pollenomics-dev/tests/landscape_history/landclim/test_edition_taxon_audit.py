"""Retain candidate labels and values without inventing cross-edition admission."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
    inspect,
)
from bijux_pollenomics_dev.landscape_history.landclim.edition_taxon_audit import (
    SINGLETON_CANDIDATES,
    candidate_rows,
    validate_source_definitions,
)

ROOT = Path(__file__).resolve().parents[5]


def test_source_matched_cells_preserve_singleton_evidence_and_refusal() -> None:
    result = inspect(ROOT)
    candidates = result["singleton_candidates"]["rows"]
    assert len(candidates) == 135 * 6
    assert {row["cross_edition_status"] for row in candidates} == {"not_admitted"}
    assert all(row["cross_edition_difference_pp"] is None for row in candidates)
    assert Counter(
        "missing" if row["landclim_ii"] is None else row["landclim_ii"]["row_status"]
        for row in candidates
    ) == {"eligible": 744, "no_data": 30, "invalid": 6, "missing": 30}
    admitted = [
        row
        for row in candidates
        if row["landclim_ii_within_edition_arithmetic"] is not None
    ]
    assert len(admitted) == 744
    assert all(
        row["landclim_ii_within_edition_arithmetic"]
        == {"mean_equal": True, "standard_error_equal": True}
        for row in admitted
    )
    assert {
        row["landclim_i"]["unit"] for row in candidates if row["landclim_i"] is not None
    } == {"proportion_of_grid_cell"}
    assert {
        row["landclim_ii"]["unit"]
        for row in candidates
        if row["landclim_ii"] is not None
    } == {"percentage_cover"}


def test_missing_and_zero_are_distinct_and_never_compared() -> None:
    key = ("cell", "0-100 BP")
    rows: list[dict[str, Any]] = [
        {
            "physical_cell": key[0],
            "window": key[1],
            "landclim_i": {"status": "eligible"},
            "landclim_ii": None,
        }
    ]
    source = {
        "mean": {item[0]: 0.0 for item in SINGLETON_CANDIDATES},
        "se": {item[0]: None for item in SINGLETON_CANDIDATES},
    }
    output = candidate_rows(rows, {key: source}, {})
    assert all(item["landclim_i"]["mean"] == 0 for item in output)
    assert all(item["landclim_i"]["standard_error"] is None for item in output)
    assert all(
        item["landclim_ii"] is None and item["cross_edition_difference_pp"] is None
        for item in output
    )
    changed = deepcopy(rows)
    changed[0]["landclim_ii"] = {"status": "eligible"}
    with pytest.raises(ValueError, match="population differs"):
        candidate_rows(changed, {key: source}, {})


def test_missing_eligible_value_is_refused_but_invalid_row_is_retained() -> None:
    key = ("cell", "0-100 BP")
    row: dict[str, Any] = {
        "physical_cell": key[0],
        "window": key[1],
        "landclim_i": None,
        "landclim_ii": {"status": "eligible"},
    }
    names = {name for pft, _, taxon, _ in SINGLETON_CANDIDATES for name in (pft, taxon)}
    source: dict[str, dict[str, float | None]] = {
        "mean": dict.fromkeys(names, 0.0),
        "se": dict.fromkeys(names, 0.0),
    }
    source["mean"]["Picea"] = None
    with pytest.raises(ValueError, match="Eligible singleton source value is missing"):
        candidate_rows([row], {}, {key: source})
    row["landclim_ii"] = {"status": "invalid", "reason": "missing source value"}
    candidate = candidate_rows([row], {}, {key: source})[0]
    assert candidate["landclim_ii"]["taxon_mean"] is None
    assert candidate["landclim_ii"]["row_reason"] == "missing source value"
    assert candidate["landclim_ii_within_edition_arithmetic"] is None
    assert candidate["cross_edition_difference_pp"] is None


def test_source_definition_change_is_refused() -> None:
    content = (
        ROOT / "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv"
    ).read_bytes()
    validate_source_definitions(content)
    with pytest.raises(ValueError, match="singleton candidate definitions changed"):
        validate_source_definitions(
            content.replace(b"Picea abies", b"Picea unknown", 1)
        )
