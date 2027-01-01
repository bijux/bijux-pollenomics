"""Conditional human and natural explanation support controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.interpretation_support import (
    Evidence,
    Explanation,
    Prediction,
    assess,
)


def test_shared_pollen_signal_cannot_separate_natural_and_human_explanations() -> None:
    evidence = (
        Evidence(
            "open", "open cover", "fraction", "lake", "century", "pollen", F(1, 2)
        ),
        Evidence(
            "cereal", "cereal pollen", "fraction", "lake", "century", "pollen", F(1, 10)
        ),
        Evidence(
            "land use", "cultivated area", "fraction", "lake", "century", None, None
        ),
    )
    models = (
        Explanation(
            "natural",
            (
                Prediction("open", "open cover", "fraction", F(1, 2)),
                Prediction("cereal", "cereal pollen", "fraction", F(1, 10)),
                Prediction("land use", "cultivated area", "fraction", F(0)),
            ),
        ),
        Explanation(
            "human",
            (
                Prediction("open", "open cover", "fraction", F(1, 2)),
                Prediction("cereal", "cereal pollen", "fraction", F(1, 10)),
                Prediction("land use", "cultivated area", "fraction", F(1, 4)),
            ),
        ),
    )
    result = assess(evidence, models, site="lake", window="century")
    assert result.compatible == ("natural", "human")
    assert result.unavailable == ("land use",)
    assert result.shared_ancestry == ("pollen",)
    assert result.unknown_ancestry == ()


def test_unavailable_ancestry_and_mismatched_support_are_explicit() -> None:
    evidence = (Evidence("map", "use", "fraction", "lake", "century", None, F(1, 4)),)
    models = (
        Explanation("natural", (Prediction("map", "use", "fraction", F(0)),)),
        Explanation("human", (Prediction("map", "use", "fraction", F(1, 4)),)),
    )
    result = assess(evidence, models, site="lake", window="century")
    assert result.compatible == ("human",)
    assert result.unknown_ancestry == ("map",)
    with pytest.raises(ValueError, match="matched evidence"):
        assess(evidence, models, site="other", window="century")
    with pytest.raises(ValueError):
        Evidence("map", "use", "", "lake", "century", None, F(1))


def test_prediction_axes_require_identity_quantity_unit_and_order() -> None:
    evidence = (
        Evidence("a", "open cover", "fraction", "lake", "window", "source", F(1, 2)),
        Evidence(
            "b", "cereal pollen", "fraction", "lake", "window", "source", F(1, 10)
        ),
    )
    first = Prediction("a", "open cover", "fraction", F(1, 2))
    second = Prediction("b", "cereal pollen", "fraction", F(1, 10))
    bad_axes = (
        (second, first),
        (first,),
        (first, first),
        (first, Prediction("b", "cereal pollen", "percent", F(1, 10))),
        (first, Prediction("b", "cereal cover", "fraction", F(1, 10))),
        (first, Prediction("c", "cereal pollen", "fraction", F(1, 10))),
    )
    for predictions in bad_axes:
        with pytest.raises(ValueError, match="matched evidence"):
            assess(
                evidence,
                (Explanation("candidate", predictions),),
                site="lake",
                window="window",
            )
    with pytest.raises(ValueError, match="matched evidence"):
        assess(
            (evidence[0], evidence[0]),
            (Explanation("candidate", (first, first)),),
            site="lake",
            window="window",
        )
    with pytest.raises(ValueError):
        Prediction(" a", "open cover", "fraction", F(1, 2))
