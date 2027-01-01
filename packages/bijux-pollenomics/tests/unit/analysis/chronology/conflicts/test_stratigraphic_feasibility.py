"""Chronology feasibility keeps uncertain relationships distinct."""

import pytest

from bijux_pollenomics.analysis.chronology.conflicts.stratigraphic_feasibility import (
    Edge,
    Event,
    feasible_events,
)


def test_cycle_bounds_contemporaneity_and_held_relationship() -> None:
    events = (Event("a", (1, 2)), Event("b", (1, 2)))
    assert feasible_events(events, (Edge("a", "b", True, True),)).witness == (
        ("a", 1),
        ("b", 2),
    )
    assert (
        feasible_events(
            events, (Edge("a", "b", True, True), Edge("b", "a", True, True))
        ).witness
        is None
    )
    assert (
        feasible_events(
            (Event("a", (2,)), Event("b", (1,))), (Edge("a", "b", False, True),)
        ).witness
        is None
    )
    assert (
        feasible_events(
            (Event("a", (1,)), Event("b", (1,))), (Edge("a", "b", False, True),)
        ).witness
        is not None
    )
    uncertain = Edge("b", "a", True, False)
    result = feasible_events(events, (Edge("a", "b", True, True), uncertain))
    assert result.witness is not None and result.held == (uncertain,)


def test_search_cap_and_invalid_inputs_refuse_a_certificate() -> None:
    with pytest.raises(ValueError, match="search limit"):
        feasible_events((Event("a", (1, 2)), Event("b", (1, 2))), (), limit=3)
    with pytest.raises(ValueError, match="known events"):
        feasible_events((Event("a", (1,)),), (Edge("a", "missing", True, True),))
