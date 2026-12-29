"""Model membership is a joint sequence choice, never independent dates."""

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.assignments import (
    ModelSupport,
    check_assignment,
    paired_site_bounds,
)


def test_old_and_young_alternatives_cannot_form_a_mixed_pair() -> None:
    rows = [
        ModelSupport("d", "site", "old", True, False, "d"),
        ModelSupport("d", "site", "young", False, True, "d"),
    ]
    bounds = paired_site_bounds(rows)
    assert (
        bounds["minimum_paired_source_sites"]
        == bounds["maximum_paired_source_sites"]
        == 0
    )
    assert check_assignment(rows, {"d": "old"}) == {"site": False}
    assert check_assignment(rows, {"d": "young"}) == {"site": False}
    with pytest.raises(ValueError, match="outside its dataset"):
        check_assignment(rows, {"d": "old+young"})
    assert bounds == paired_site_bounds(list(reversed(rows)))


def test_extrema_have_attainable_whole_model_witnesses_and_sites_are_counted_once() -> (
    None
):
    rows = [
        ModelSupport("d1", "site", "a", True, True, "d1"),
        ModelSupport("d1", "site", "b", True, False, "d1"),
        ModelSupport("d2", "site", "c", False, False, "d2"),
        ModelSupport("d3", "other", "e", True, True, "d3"),
    ]
    result = paired_site_bounds(rows)
    assert result["minimum_assignment"] is not None
    assert result["maximum_assignment"] is not None
    assert (
        result["minimum_paired_source_sites"],
        result["maximum_paired_source_sites"],
    ) == (1, 2)
    assert (
        sum(
            x is True
            for x in check_assignment(rows, result["minimum_assignment"]).values()
        )
        == 1
    )
    assert (
        sum(
            x is True
            for x in check_assignment(rows, result["maximum_assignment"]).values()
        )
        == 2
    )


def test_unknown_support_expands_bound_without_fabricating_witness() -> None:
    rows = [ModelSupport("d", "site", "a", None, True, "d")]
    result = paired_site_bounds(rows)
    assert result["minimum_paired_source_sites"] == 0
    assert result["maximum_paired_source_sites"] == 1
    assert result["minimum_assignment"] is None
    assert result["maximum_assignment"] is None


def test_a_known_paired_dataset_can_resolve_site_support_despite_unknown_peer() -> None:
    rows = [
        ModelSupport("d", "site", "a", None, True, "d"),
        ModelSupport("e", "site", "b", True, True, "e"),
    ]
    result = paired_site_bounds(rows)
    assert (
        result["minimum_paired_source_sites"]
        == result["maximum_paired_source_sites"]
        == 1
    )
    assert result["minimum_assignment"] is not None
    assert result["maximum_assignment"] is not None
    assert check_assignment(rows, result["minimum_assignment"]) == {"site": True}
    assert check_assignment(rows, result["maximum_assignment"]) == {"site": True}


def test_missing_or_conflicting_dataset_models_are_refused() -> None:
    row = ModelSupport("d", "site", "a", True, True, "d")
    with pytest.raises(ValueError):
        paired_site_bounds([row, row])
    with pytest.raises(ValueError):
        paired_site_bounds([row, ModelSupport("d", "different", "b", True, True, "d")])
    with pytest.raises(ValueError):
        check_assignment([row], {})


def test_shared_unit_cannot_choose_incompatible_models_per_dataset() -> None:
    rows = [
        ModelSupport("d1", "site", "a", True, True, "unit"),
        ModelSupport("d1", "site", "b", False, False, "unit"),
        ModelSupport("d2", "site", "a", False, False, "unit"),
        ModelSupport("d2", "site", "b", True, True, "unit"),
    ]
    bounds = paired_site_bounds(rows)
    assert (
        bounds["minimum_paired_source_sites"]
        == bounds["maximum_paired_source_sites"]
        == 1
    )
    assert bounds["minimum_assignment"] is not None
    assert bounds["minimum_assignment"]["d1"] == bounds["minimum_assignment"]["d2"]
    with pytest.raises(ValueError, match="must share one chronology"):
        check_assignment(rows, {"d1": "b", "d2": "a"})
    with pytest.raises(ValueError, match="incomplete model rosters"):
        paired_site_bounds(rows[:-1])


def test_finite_shared_unit_bounds_match_enumerated_assignments() -> None:
    from itertools import product

    roster = (
        ("u1", "d1", "a"),
        ("u1", "d1", "b"),
        ("u1", "d2", "a"),
        ("u1", "d2", "b"),
        ("u2", "d3", "c"),
        ("u2", "d3", "d"),
        ("u2", "d4", "c"),
        ("u2", "d4", "d"),
    )
    for values in product((True, False, None), repeat=len(roster)):
        rows = [
            ModelSupport(dataset, "site", model, values[i], True, unit)
            for i, (unit, dataset, model) in enumerate(roster)
        ]
        outcomes = [
            check_assignment(
                rows, {"d1": first, "d2": first, "d3": second, "d4": second}
            )["site"]
            for first, second in product(("a", "b"), ("c", "d"))
        ]
        bounds = paired_site_bounds(rows)
        assert bounds["minimum_paired_source_sites"] == min(
            int(value is True) for value in outcomes
        )
        assert bounds["maximum_paired_source_sites"] == max(
            int(value is not False) for value in outcomes
        )
        if bounds["minimum_assignment"] is not None:
            assert check_assignment(rows, bounds["minimum_assignment"])["site"] is bool(
                bounds["minimum_paired_source_sites"]
            )
        if bounds["maximum_assignment"] is not None:
            assert check_assignment(rows, bounds["maximum_assignment"])["site"] is bool(
                bounds["maximum_paired_source_sites"]
            )
