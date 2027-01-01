"""Synthetic controls for finite evidence and posterior event enclosures."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval
from bijux_pollenomics.analysis.uncertainty.finite_evidence import (
    Cell,
    bayes_factor,
    finite_evidence,
)


def exact(value: F) -> Interval:
    return Interval(value, value)


def test_piecewise_likelihood_and_prior_sensitivity() -> None:
    # Domain [0,2], uniform density 1/2 and likelihood 1/2 on [0,1), 1 on [1,2].
    first = finite_evidence(
        (Cell(F(1, 2), exact(F(1, 2)), True), Cell(F(1, 2), exact(F(1)), False)),
        support_covered=True,
    )
    assert first.total == exact(F(3, 4))
    assert first.posterior_event() == exact(F(1, 3))
    alternative = finite_evidence(
        (Cell(F(3, 4), exact(F(1, 2)), True), Cell(F(1, 4), exact(F(1)), False)),
        support_covered=True,
    )
    assert alternative.total == exact(F(5, 8))
    assert bayes_factor(first.total, alternative.total) == exact(F(6, 5))


def test_event_and_complement_share_evidence_and_uncertainty() -> None:
    result = finite_evidence(
        (
            Cell(F(1, 2), Interval(F(1), F(2)), True),
            Cell(F(1, 2), Interval(F(1), F(2)), False),
        ),
        support_covered=True,
    )
    assert result.total == Interval(F(1), F(2))
    assert result.posterior_event() == Interval(F(1, 3), F(2, 3))
    # A shared multiplicative error ties the two cell integrals together.
    for shared_scale in (F(1), F(3, 2), F(2)):
        actual_event = shared_scale / 2
        actual_total = shared_scale
        posterior = actual_event / actual_total
        assert (
            result.posterior_event().lower
            <= posterior
            <= result.posterior_event().upper
        )
    impossible = finite_evidence(
        (Cell(F(1), exact(F(1)), False),), support_covered=True
    )
    assert impossible.posterior_event() == exact(F(0))


def test_zero_evidence_and_missing_tail_are_refused() -> None:
    zero = finite_evidence((Cell(F(1), exact(F(0)), True),), support_covered=True)
    with pytest.raises(ValueError, match="positive lower evidence"):
        zero.posterior_event()
    with pytest.raises(ValueError, match="denominator"):
        bayes_factor(exact(F(1)), Interval(F(0), F(1)))
    with pytest.raises(ValueError, match="tail"):
        finite_evidence((Cell(F(1), exact(F(1)), True),), support_covered=False)
    with pytest.raises(ValueError, match="normalized"):
        finite_evidence((Cell(F(1, 2), exact(F(1)), True),), support_covered=True)
    with pytest.raises(ValueError, match="Likelihood"):
        Cell(F(1), Interval(F(-1), F(1)), True)


def test_arbitrarily_small_positive_evidence_and_uncertified_positivity() -> None:
    for exponent in (10, 100, 1000):
        tiny = F(1, 10**exponent)
        positive = finite_evidence(
            (Cell(F(1), exact(tiny), True),), support_covered=True
        )
        assert positive.total == exact(tiny)
        assert positive.posterior_event() == exact(F(1))
        assert bayes_factor(exact(tiny), exact(tiny)) == exact(F(1))
        uncertain = finite_evidence(
            (Cell(F(1), Interval(F(0), tiny), True),), support_covered=True
        )
        with pytest.raises(ValueError, match="positive lower evidence"):
            uncertain.posterior_event()
        with pytest.raises(ValueError, match="denominator"):
            bayes_factor(exact(tiny), uncertain.total)
