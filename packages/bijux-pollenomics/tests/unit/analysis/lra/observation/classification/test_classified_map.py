"""Exact controls for the information retained by map colors."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.classification.classified_map import (
    Interval,
    Legend,
)
from bijux_pollenomics.reporting.modeled_context.manifest import _palette_contract


def test_actual_atlas_upper_inclusive_thresholds_and_missing_values() -> None:
    rows = _palette_contract()
    maxima = []
    for row in rows:
        maximum = row["maximum"]
        assert isinstance(maximum, int) and not isinstance(maximum, bool)
        maxima.append(F(maximum))
    legend = Legend(
        tuple(maxima),
        tuple(str(row["label"]) for row in rows),
    )
    assert legend.classify(F(0)) == rows[0]["label"]
    for index, maximum in enumerate(legend.maxima[:-1]):
        assert legend.classify(maximum) == rows[index]["label"]
        assert legend.classify(maximum + F(1, 1000)) == rows[index + 1]["label"]
    assert legend.classify(None) is None
    with pytest.raises(ValueError, match="outside"):
        legend.classify(F(-1))


def test_same_color_can_support_different_conclusions_and_sharp_diameter() -> None:
    legend = Legend((F(30), F(100)), ("low", "high"))
    assert legend.classify(F(10)) == legend.classify(F(25)) == "low"
    assert F(10) < 20 < F(25)
    first = legend.inverse_images()[0]
    assert first == Interval(F(0), F(30), True, True)
    assert first.diameter == 30
    narrowed = first.intersection(Interval(F(7), F(7), True, True))
    assert narrowed is not None and narrowed.diameter == 0


def test_invalid_label_and_endpoint_flag_are_refused() -> None:
    with pytest.raises(ValueError, match="legend"):
        Legend((F(100),), ("  ",))
    with pytest.raises(ValueError, match="boolean"):
        Interval(F(0), F(1), 1, True)  # type: ignore[arg-type]


def test_uncertainty_intersects_every_class_with_exact_boundary_semantics() -> None:
    legend = Legend((F(10), F(30), F(100)), ("a", "b", "c"))
    assert legend.compatible(Interval(F(10), F(10), True, True)) == ("a",)
    assert legend.compatible(Interval(F(10), F(30), False, True)) == ("b",)
    assert legend.compatible(Interval(F(10), F(30), True, True)) == ("a", "b")
    assert legend.compatible(Interval(F(5), F(40), True, True)) == ("a", "b", "c")
    assert legend.compatible(Interval(F(11), F(29), True, True)) == ("b",)
    assert legend.unique_class(Interval(F(11), F(29), True, True)) == "b"
    assert legend.unique_class(Interval(F(10), F(30), True, True)) is None
    for interval in (
        Interval(F(101), None, True, False),
        Interval(F(-5), F(5), True, True),
        Interval(F(95), F(105), True, True),
    ):
        with pytest.raises(ValueError, match="outside"):
            legend.compatible(interval)
    with pytest.raises(ValueError, match="nonempty"):
        Interval(F(1), F(1), False, True)


def test_clipping_is_explicit_and_makes_edge_class_inverse_unbounded() -> None:
    legend = Legend((F(25), F(100)), ("low", "high"), clip=True)
    assert legend.classify(F(-50)) == "low"
    assert legend.classify(F(120)) == "high"
    assert legend.inverse_images()[0].diameter is None
    assert legend.inverse_images()[1].diameter is None
    with pytest.raises(ValueError, match="maxima"):
        Legend((F(50), F(50), F(100)), ("a", "b", "c"))


def test_atlas_discloses_classification_loss() -> None:
    from bijux_pollenomics.reporting.map_document.template import MAP_DOCUMENT_TEMPLATE

    assert "Colors show an estimate class, not uncertainty." in MAP_DOCUMENT_TEMPLATE
