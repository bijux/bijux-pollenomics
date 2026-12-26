"""A shared mathematical offset is not a selected chronology."""

from fractions import Fraction
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.landclim_cereal_screen.source import EDGES
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.scenarios import (
    uniform_shift_scenario,
)

from .test_claims import claim

ROSTER = frozenset({"0", "1", "2", "3"})


def _entries() -> list[tuple[dict[str, Any], dict[str, Any]]]:
    owner = {
        "site_id": "site",
        "collection_unit_id": "neotoma:collection-unit:12",
        "dataset_id": "dataset",
        "country_code": "SE",
    }
    return [
        (
            {
                "sample_id": str(i),
                "source_depth": i,
                "source_payload": {"depth": i},
                **owner,
            },
            {
                **claim(age, None, None),
                "source_payload": {
                    "age": age,
                    "ageyounger": None,
                    "ageolder": None,
                    "agetype": "Calibrated radiocarbon years BP",
                    "chronologyid": 25792,
                },
                **owner,
                "subject_id": str(i),
                "subject_type": "sample",
                "chronology_id": "neotoma:chronology:12:25792",
            },
        )
        for i, age in enumerate((19, 74, 130, 185))
    ]


def _model() -> dict[str, object]:
    return {
        "chronology_id": "neotoma:chronology:12:25792",
        "collection_unit_id": "neotoma:collection-unit:12",
        "site_id": "site",
        "country_code": "SE",
        "source_payload": {"chronologyid": 25792},
    }


def test_shared_shift_moves_boundary_without_selecting_chronology() -> None:
    result = uniform_shift_scenario(
        _entries(),
        model=_model(),
        expected_sample_ids=ROSTER,
        shift=Fraction(26),
        edges=EDGES,
    )
    rows = result["samples"]
    assert [row["original_point_bp"] for row in rows] == ["19", "74", "130", "185"]
    assert [row["shifted_point_bp"] for row in rows] == ["45", "100", "156", "211"]
    assert (
        rows[1]["original_window"] == "0-100" and rows[1]["shifted_window"] == "100-350"
    )
    assert rows[1]["shift_to_100_bp"] == "26"
    assert (
        result["chronology_selected"] is False
        and result["plausibility"] == "not_assessed"
    )
    assert result == uniform_shift_scenario(
        _entries()[::-1],
        model=_model(),
        expected_sample_ids=ROSTER,
        shift=Fraction(26),
        edges=EDGES,
    )


def test_mixed_owners_or_unqualified_shift_are_refused() -> None:
    with pytest.raises(ValueError, match="roster differs"):
        uniform_shift_scenario(
            _entries()[:-1],
            model=_model(),
            expected_sample_ids=ROSTER,
            shift=Fraction(26),
            edges=EDGES,
        )
    entries = _entries()
    entries[0][1]["chronology_id"] = "other"
    with pytest.raises(ValueError, match="owner"):
        uniform_shift_scenario(
            entries,
            model=_model(),
            expected_sample_ids=ROSTER,
            shift=Fraction(26),
            edges=EDGES,
        )
    with pytest.raises(ValueError, match="25 ordered"):
        uniform_shift_scenario(
            _entries(),
            model=_model(),
            expected_sample_ids=ROSTER,
            shift=Fraction(26),
            edges=(0, 100),
        )
    model = _model()
    model["source_payload"] = {"chronologyid": True}
    with pytest.raises(ValueError, match="model"):
        uniform_shift_scenario(
            _entries(),
            model=model,
            expected_sample_ids=ROSTER,
            shift=Fraction(26),
            edges=EDGES,
        )
    entries = _entries()
    entries[0][0]["source_depth"] = 999
    with pytest.raises(ValueError, match="depth"):
        uniform_shift_scenario(
            entries,
            model=_model(),
            expected_sample_ids=ROSTER,
            shift=Fraction(26),
            edges=EDGES,
        )
    entries = _entries()
    entries[0][1]["source_payload"]["chronologyid"] = True
    with pytest.raises(ValueError, match="owner"):
        uniform_shift_scenario(
            entries,
            model=_model(),
            expected_sample_ids=ROSTER,
            shift=Fraction(26),
            edges=EDGES,
        )


def test_uniform_shift_preserves_source_interval_without_trimming() -> None:
    entries = _entries()
    original = entries[0][1]
    with_bounds = claim(19, -26, 82)
    cast(dict[str, Any], with_bounds["source_payload"])["chronologyid"] = 25792
    for key in with_bounds:
        original[key] = with_bounds[key]
    result = uniform_shift_scenario(
        entries,
        model=_model(),
        expected_sample_ids=ROSTER,
        shift=Fraction(26),
        edges=EDGES,
    )
    assert result["samples"][0]["original_interval_bp"] == ["-26", "82"]
    assert result["samples"][0]["shifted_interval_bp"] == ["0", "108"]
