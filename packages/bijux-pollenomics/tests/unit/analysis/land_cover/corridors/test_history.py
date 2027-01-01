"""Finite path and common-edge certificates, not historical movement."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.land_cover.corridors.history import (
    Edge,
    common_edge,
    histories,
)


def network() -> tuple[Edge, ...]:
    return (
        Edge("sa", "s", "a", Q(1)),
        Edge("at", "a", "t", Q(1)),
        Edge("sb", "s", "b", Q(1)),
        Edge("bt", "b", "t", Q(1)),
        Edge("tu", "t", "u", Q(1)),
    )


def test_same_detected_time_two_corridors_and_common_edge() -> None:
    paths = histories(
        network(), ("s",), "u", {"u": (Q(4), Q(4))}, {"u": (Q(1), Q(1))}, "shortest"
    )
    assert {p.edges for p in paths} == {("sa", "at", "tu"), ("sb", "bt", "tu")}
    verdict, witness = common_edge(paths, "sa")
    assert (
        verdict == "avoidable"
        and witness is not None
        and witness.edges == ("sb", "bt", "tu")
    )
    assert common_edge(paths, "tu") == ("universal", None)


def test_unique_observed_intermediate_and_infeasible_family() -> None:
    paths = histories(
        network(), ("s",), "u", {"a": (Q(1), Q(1))}, {"a": (Q(0), Q(0))}, "shortest"
    )
    assert len(paths) == 1 and paths[0].edges == ("sa", "at", "tu")
    none = histories(
        network(), ("s",), "u", {"u": (Q(0), Q(0))}, {"u": (Q(0), Q(0))}, "all"
    )
    assert common_edge(none, "tu") == ("infeasible", None)


def test_shortest_is_chosen_before_observation_filter_and_unknown_seeds() -> None:
    edges = (
        Edge("direct", "s", "u", Q(1)),
        Edge("sa", "s", "a", Q(1)),
        Edge("au", "a", "u", Q(1)),
    )
    obs, delays = {"u": (Q(2), Q(2))}, {"u": (Q(0), Q(0))}
    assert histories(edges, ("s",), "u", obs, delays, "shortest") == ()
    assert histories(edges, ("s",), "u", obs, delays, "all")[0].edges == ("sa", "au")
    asymmetric = (Edge("su", "s", "u", Q(1)), Edge("au", "a", "u", Q(2)))
    assert {
        p.seed for p in histories(asymmetric, ("s", "a"), "u", {}, {}, "shortest")
    } == {"s", "a"}
    with pytest.raises(ValueError):
        histories(edges, ("s",), "u", obs, {}, "all")


def test_synthetic_graph_artifact_is_accessible_xml() -> None:
    from pathlib import Path
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.land_cover.corridors import history

    svg = ElementTree.parse(Path(history.__file__).with_suffix(".svg")).getroot()
    assert "two unit-cost corridors" in svg.attrib["aria-label"]
