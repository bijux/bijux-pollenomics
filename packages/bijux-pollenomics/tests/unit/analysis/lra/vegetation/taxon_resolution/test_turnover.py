"""Exact finite ecological turnover in jointly admitted states."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.vegetation.taxon_resolution.turnover import (
    Observation,
    bounds,
    distance,
)


def test_hidden_turnover_and_common_resolution() -> None:
    a = Observation(("a", "b"), (F(1), F(0)), ((0, 1),), "first")
    b = Observation(("a", "b"), (F(0), F(1)), ((0, 1),), "second")
    mapping = {
        (source, name): name
        for source in ("first", "second", "fine", "coarse", "other")
        for name in ("a", "b")
    }
    assert a.reported() == b.reported() == (F(1),)
    lo, hi, lo_pair, hi_pair = bounds(((a, a), (a, b)), mapping)
    assert (lo, hi) == (0, 1)
    assert lo_pair == (a, a) and hi_pair == (a, b)
    assert distance(a, b, mapping) == 1


def test_classification_only_and_required_change() -> None:
    fine = Observation(("a", "b"), (F(1, 2), F(1, 2)), ((0,), (1,)), "fine")
    coarse = Observation(("a", "b"), (F(1, 2), F(1, 2)), ((0, 1),), "coarse")
    other = Observation(("a", "b"), (F(3, 4), F(1, 4)), ((0,), (1,)), "other")
    mapping = {
        (source, name): name
        for source in ("first", "second", "fine", "coarse", "other")
        for name in ("a", "b")
    }
    assert fine.reported() != coarse.reported()
    assert distance(fine, coarse, mapping) == 0
    assert bounds(((fine, other),), mapping)[:2] == (F(1, 4), F(1, 4))
    grouped_other = Observation(("a", "b"), (F(3, 4), F(1, 4)), ((0, 1),), "other")
    assert bounds(((fine, grouped_other),), mapping)[:2] == (F(1, 4), F(1, 4))


def test_unequal_universes_and_unqualified_crosswalk() -> None:
    first = Observation(("a",), (F(1),), ((0,),), "source1")
    second = Observation(("b", "c"), (F(1, 2), F(1, 2)), ((0, 1),), "source2")
    with pytest.raises(ValueError):
        distance(first, second, {("source1", "a"): "a"})
    assert distance(
        first,
        second,
        {("source1", "a"): "a", ("source2", "b"): "a", ("source2", "c"): "c"},
    ) == F(1, 2)
    with pytest.raises(ValueError):
        bounds((), {("source1", "a"): "a"})


def test_shared_calibration_is_not_independent_relaxation() -> None:
    from bijux_pollenomics.analysis.lra.vegetation.diversity import normalized_response

    a = Observation(("a", "b"), (F(1), F(0)), ((0, 1),), "first")
    b = Observation(("a", "b"), (F(0), F(1)), ((0, 1),), "second")
    mapping = {
        (source, name): name
        for source in ("first", "second", "fine", "coarse", "other")
        for name in ("a", "b")
    }
    # Equal positive productivity and the common coarse pollen operator give
    # the same admitted observation in both periods and both states.
    assert normalized_response(a.shares, (F(1), F(1))) == a.shares
    assert normalized_response(b.shares, (F(1), F(1))) == b.shares
    assert a.reported() == b.reported() == (F(1),)
    # The joint family represents two matched scenarios; the relaxation
    # also pairs alternatives that cannot coexist under shared calibration.
    joint = ((a, b), (b, a))
    relaxed = joint + ((a, a), (b, b))
    assert bounds(joint, mapping)[:2] == (F(1), F(1))
    assert bounds(relaxed, mapping)[:2] == (F(0), F(1))


def test_shared_calibration_uncertainty_figure() -> None:
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.lra.vegetation.taxon_resolution.turnover import (
        synthetic_uncertainty_svg,
    )

    figure = synthetic_uncertainty_svg()
    root = ElementTree.fromstring(figure)
    text = " ".join(root.itertext())
    assert "Shared: [1, 1]" in text
    assert "Relaxed: [0, 1]" in text
    assert root.attrib["role"] == "img"


def test_different_count_denominators_and_reporting_resolutions() -> None:
    # Same source-qualified two-concept universe, reported on distinct groupings.
    first_counts, second_counts = (1, 1), (3, 1)
    first = Observation(
        ("a", "b"),
        tuple(F(x, sum(first_counts)) for x in first_counts),
        ((0,), (1,)),
        "one",
    )
    second = Observation(
        ("a", "b"),
        tuple(F(x, sum(second_counts)) for x in second_counts),
        ((0, 1),),
        "two",
    )
    crosswalk = {
        (source, concept): concept
        for source in ("one", "two")
        for concept in ("a", "b")
    }
    assert (first.reported(), second.reported()) == ((F(1, 2), F(1, 2)), (F(1),))
    assert bounds(((first, second),), crosswalk)[:2] == (F(1, 4), F(1, 4))
    with pytest.raises(ValueError):
        distance(first, second, {("one", "a"): "a", ("one", "b"): "b"})


def test_unqualified_source_and_crosswalk_names_are_refused() -> None:
    with pytest.raises(ValueError):
        Observation(("a",), (F(1),), ((0,),), " source ")
    first = Observation(("a",), (F(1),), ((0,),), "one")
    second = Observation(("a",), (F(1),), ((0,),), "two")
    with pytest.raises(ValueError):
        distance(first, second, {("one", "a"): "a", ("two", "a"): " a "})


def test_same_observed_pollen_shared_vs_independent_productivity() -> None:
    from bijux_pollenomics.analysis.lra.vegetation.diversity import normalized_response

    equal = (F(1, 2), F(1, 2))
    unequal = (F(1, 4), F(3, 4))
    assert normalized_response(equal, (F(1), F(1))) == equal
    assert normalized_response(unequal, (F(3), F(1))) == equal
    a = Observation(("a", "b"), equal, ((0,), (1,)), "site")
    b = Observation(("a", "b"), unequal, ((0,), (1,)), "site")
    mapping = {("site", "a"): "a", ("site", "b"): "b"}
    shared = ((a, a), (b, b))
    independent = shared + ((a, b), (b, a))
    assert bounds(shared, mapping)[:2] == (F(0), F(0))
    assert bounds(independent, mapping)[:2] == (F(0), F(1, 4))
