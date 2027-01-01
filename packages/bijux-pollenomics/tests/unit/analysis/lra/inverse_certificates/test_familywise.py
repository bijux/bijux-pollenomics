from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.familywise import (
    Hypothesis,
    bonferroni,
)


def test_primary_and_exploratory_decisions() -> None:
    family = (
        Hypothesis("a", Q(1, 100), True),
        Hypothesis("b", Q(3, 100), True),
        Hypothesis("explore", Q(1, 1000), False),
    )
    assert [(d.name, d.rejected) for d in bonferroni(family, Q(1, 20))] == [
        ("a", True),
        ("b", False),
        ("explore", None),
    ]


def test_missing_invalid_and_duplicate_primary_are_refused() -> None:
    with pytest.raises(ValueError):
        bonferroni((Hypothesis("a", None, True),), Q(1, 20))
    with pytest.raises(ValueError):
        bonferroni((Hypothesis("a", Q(2), True),), Q(1, 20))
    with pytest.raises(ValueError):
        bonferroni((Hypothesis("a", Q(0), True), Hypothesis("a", Q(0), True)), Q(1, 20))
    with pytest.raises(ValueError):
        bonferroni((Hypothesis("a", None, False),), Q(1, 20))


def test_threshold_is_inclusive_and_exploratory_missing_is_retained() -> None:
    family = (Hypothesis("primary", Q(1, 20), True), Hypothesis("explore", None, False))
    assert [d.rejected for d in bonferroni(family, Q(1, 20))] == [True, None]


def test_noncanonical_hypothesis_names_are_refused() -> None:
    with pytest.raises(ValueError):
        bonferroni((Hypothesis(" a ", Q(0), True),), Q(1, 20))
