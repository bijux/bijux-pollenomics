"""Exact controls for normalized pure-anchor source factorization."""

from fractions import Fraction as F
from typing import cast

import pytest

from bijux_pollenomics.analysis.lra.observation.source_attribution.anchored_factorization import (
    recover_anchored,
)


def test_qualified_anchors_identify_source_and_contribution_matrices() -> None:
    y = ((F(3, 2), F(3, 4), F(1)), (F(1, 2), F(9, 4), F(1)))
    w, h = recover_anchored(y, (0, 1))
    assert w == ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4)))
    assert h == ((F(2), F(0), F(1)), (F(0), F(3), F(1)))
    assert (
        tuple(
            tuple(sum((w[i][k] * h[k][j] for k in range(2)), F(0)) for j in range(3))
            for i in range(2)
        )
        == y
    )


def test_anchors_without_rank_do_not_identify_mixture_weights() -> None:
    y = ((F(1, 2), F(1, 2), F(1, 2)), (F(1, 2), F(1, 2), F(1, 2)))
    w = ((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)))
    first = ((F(1), F(0), F(1)), (F(0), F(1), F(0)))
    second = ((F(1), F(0), F(1, 2)), (F(0), F(1), F(1, 2)))
    for h in (first, second):
        assert (
            tuple(
                tuple(
                    sum((w[i][k] * h[k][j] for k in range(2)), F(0)) for j in range(3)
                )
                for i in range(2)
            )
            == y
        )
    assert first != second
    with pytest.raises(ValueError, match="rank deficient"):
        recover_anchored(y, (0, 1))


def test_nonnegative_and_anchor_contracts_are_enforced() -> None:
    with pytest.raises(ValueError, match="nonnegative"):
        recover_anchored(((F(1), F(-1)), (F(0), F(1))), (0,))
    with pytest.raises(ValueError, match="positive scale"):
        recover_anchored(((F(0),), (F(0),)), (0,))
    with pytest.raises(ValueError, match="anchor"):
        recover_anchored(((F(1),),), (cast(int, []),))
    with pytest.raises(ValueError, match="nonnegative anchor cone"):
        recover_anchored(((F(3), F(1), F(1)), (F(1), F(3), F(0))), (0, 1))
    with pytest.raises(ValueError, match="outside the anchor span"):
        recover_anchored(
            ((F(1), F(0), F(0)), (F(0), F(1), F(0)), (F(0), F(0), F(1))), (0, 1)
        )
