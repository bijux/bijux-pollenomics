"""Conditional human and natural explanation support controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.interpretation_support import (
    Evidence,
    Explanation,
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
        Explanation("natural", (F(1, 2), F(1, 10), F(0))),
        Explanation("human", (F(1, 2), F(1, 10), F(1, 4))),
    )
    result = assess(evidence, models, site="lake", window="century")
    assert result.compatible == ("natural", "human")
    assert result.unavailable == ("land use",)
    assert result.shared_ancestry == ("pollen",)
    assert result.unknown_ancestry == ()


def test_unavailable_ancestry_and_mismatched_support_are_explicit() -> None:
    evidence = (Evidence("map", "use", "fraction", "lake", "century", None, F(1, 4)),)
    models = (Explanation("natural", (F(0),)), Explanation("human", (F(1, 4),)))
    result = assess(evidence, models, site="lake", window="century")
    assert result.compatible == ("human",)
    assert result.unknown_ancestry == ("map",)
    with pytest.raises(ValueError, match="matched evidence"):
        assess(evidence, models, site="other", window="century")
    with pytest.raises(ValueError):
        Evidence("map", "use", "", "lake", "century", None, F(1))
