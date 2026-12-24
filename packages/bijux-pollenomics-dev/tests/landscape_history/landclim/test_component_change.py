"""Controls for paired, weighted source-cover accounting."""

from typing import cast

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.component_change import (
    CellCover,
    summarize,
)


def _values(ol: float, al: float, rye: float, heath: float) -> dict[str, float]:
    return {
        "OL": ol,
        "AL": al,
        "Secale": rye,
        "Cerealia.t": al - rye,
        "Calluna.vulgaris": heath,
    }


def test_weighted_nested_change_and_midpoint_accounting() -> None:
    result = summarize(
        [
            CellCover("a", 1.0, _values(40, 10, 4, 5), _values(20, 5, 2, 3)),
            CellCover("b", 3.0, _values(20, 5, 1, 2), _values(10, 2.5, 0.5, 1)),
        ]
    )
    assert result["ol_change_pp"] == -12.5
    assert result["al_change_pp"] == -3.125
    assert result["noncereal_change_pp"] == -9.375
    assert result["level_term_pp"] == -3.125
    assert result["mix_term_pp"] == 0
    assert result["heath_change_pp"] == -1.25
    assert result["other_open_change_pp"] == -8.125


def test_zero_support_or_zero_open_land_never_invents_a_share() -> None:
    assert summarize([])["status"] == "unavailable"
    result = summarize([CellCover("a", 1.0, _values(0, 0, 0, 0), _values(10, 2, 1, 1))])
    assert result["composition_status"] == "zero_open_denominator"
    assert result["level_term_pp"] is None and result["mix_term_pp"] is None
    assert result["al_change_pp"] == 2


def test_mixed_signs_remain_absolute_and_duplicate_cells_fail() -> None:
    a = CellCover("a", 1.0, _values(20, 10, 5, 2), _values(18, 11, 6, 1))
    result = summarize([a])
    assert result["ol_change_pp"] == -2
    assert result["al_change_pp"] == 1
    assert result["noncereal_change_pp"] == -3
    assert cast(float, result["level_term_pp"]) + cast(
        float, result["mix_term_pp"]
    ) == pytest.approx(1)
    with pytest.raises(ValueError, match="Repeated grid"):
        summarize([a, a])


def test_non_nested_or_missing_components_are_refused() -> None:
    with pytest.raises(ValueError, match="reconcile"):
        summarize([CellCover("a", 1.0, _values(10, 11, 1, 0), _values(10, 5, 1, 1))])
    with pytest.raises(ValueError, match="missing"):
        summarize([CellCover("a", 1.0, {}, _values(10, 5, 1, 1))])
