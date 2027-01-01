"""Posterior symmetry does not turn a label into an observation."""

from fractions import Fraction as F
from typing import cast

import pytest

from bijux_pollenomics.analysis.lra.identifiability.symmetry import (
    group_invariant,
    posterior,
)


def test_swap_symmetric_prior_and_likelihood() -> None:
    group = ((0, 1, 2), (1, 0, 2))
    prior, likelihood = (F(1, 4), F(1, 4), F(1, 2)), (F(1, 2), F(1, 2), F(1, 4))
    post = posterior(prior, likelihood)
    assert post == (F(1, 3), F(1, 3), F(1, 3))
    assert all(
        group_invariant(v, group) for v in (prior, likelihood, post, (F(3), F(3), F(4)))
    )
    assert not group_invariant((F(0), F(1), F(0)), group)
    altered = posterior((F(1, 2), F(0), F(1, 2)), likelihood)
    assert altered == (F(2, 3), F(0), F(1, 3))
    assert not group_invariant(altered, group)


def test_invalid_group_and_zero_evidence_refused() -> None:
    with pytest.raises(ValueError, match="closed"):
        group_invariant((F(1),) * 3, ((0, 1, 2), (1, 2, 0)))
    with pytest.raises(ValueError, match="positive evidence"):
        posterior((F(1),), (F(0),))


def test_mutable_group_elements_are_refused() -> None:
    invalid = cast(tuple[tuple[int, ...], ...], ((0, 1), [1, 0]))
    with pytest.raises(ValueError, match="permutation"):
        group_invariant((F(1), F(1)), invalid)
