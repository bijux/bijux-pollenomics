import pytest

from bijux_pollenomics.analysis.lra.observation.panels.component_support import (
    Component,
    TaxonSupport,
    component_decisions,
)


def test_aggregate_is_separate_from_unreported_cereal() -> None:
    components = (
        Component("open", ("open-aggregate",)),
        Component("cereal", ("cereal",)),
        Component("noncereal-open", ("open-aggregate", "cereal")),
    )
    support = (
        TaxonSupport("open-aggregate", "positive", "supported", "supported"),
        TaxonSupport("cereal", "unreported", "supported", "supported"),
    )
    result = component_decisions(components, support)
    assert [r.requirements_met for r in result] == [True, False, False]
    assert result[1].reasons == (("cereal", "unreported"),)
    assert result[2].reasons == (("cereal", "unreported"),)


def test_measured_zero_and_missing_response_are_distinct() -> None:
    support = (
        TaxonSupport("cereal", "zero", "supported", "supported"),
        TaxonSupport("grass", "positive", "supported", "unknown"),
    )
    result = component_decisions(
        (
            Component("cereal", ("cereal",)),
            Component("grass", ("grass",)),
            Component("tree", ("tree",)),
        ),
        support,
    )
    assert result[0].requirements_met
    assert result[1].reasons == (("grass", "response_unknown"),)
    assert result[2].reasons == (("tree", "no_record"),)
    with pytest.raises(ValueError):
        component_decisions((Component("x", ("grass",)),), support + support)


def test_empty_support_retains_each_component_refusal() -> None:
    result = component_decisions((Component("cereal", ("cereal",)),), ())
    assert not result[0].requirements_met
    assert result[0].reasons == (("cereal", "no_record"),)


def test_non_tuple_component_rosters_are_refused() -> None:
    component = Component("cereal", ("cereal",))
    for roster in ([component], iter((component,))):
        with pytest.raises(ValueError):
            component_decisions(roster, ())
