"""Preference results preserve ties and missing evidence."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.fieldwork.preference.pareto import (
    Candidate,
    compare,
    score,
    synthetic_figure,
)


def test_dominance_ties_incomparability_and_missing() -> None:
    a, b, c, a2 = (
        Candidate("A", (F(1), F(0))),
        Candidate("B", (F(0), F(1))),
        Candidate("C", (F(0), F(0))),
        Candidate("A2", (F(1), F(0))),
    )
    assert dict(compare((a, b, c, a2))) == {
        "A": (),
        "B": (),
        "C": ("A", "B", "A2"),
        "A2": (),
    }
    assert dict(compare((a, b, c, Candidate("D", (None, F(1)))))) == {
        "A": None,
        "B": None,
        "C": ("A", "B"),
        "D": None,
    }
    assert score((F(1), F(0)), (F(3, 4), F(1, 4))) > score(
        (F(0), F(1)), (F(3, 4), F(1, 4))
    )
    assert score((F(1), F(0)), (F(1, 4), F(3, 4))) < score(
        (F(0), F(1)), (F(1, 4), F(3, 4))
    )
    assert "Synthetic utility" in synthetic_figure()


def test_invalid_comparison_and_utility_refused() -> None:
    with pytest.raises(ValueError, match="distinct"):
        compare((Candidate("A", (F(1),)), Candidate("A", (F(0),))))
    with pytest.raises(ValueError, match="positive weights"):
        score((F(1),), (F(0),))
