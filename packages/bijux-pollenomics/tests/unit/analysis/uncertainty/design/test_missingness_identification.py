"""The same observed law can arise from distinct missingness mechanisms."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.design.missingness_identification import (
    summarize_missingness,
)


def test_identical_observables_allow_different_complete_frame_means() -> None:
    mar = (
        (False, True, F(1, 4)),
        (True, True, F(1, 4)),
        (False, False, F(1, 4)),
        (True, False, F(1, 4)),
    )
    nonignorable = (
        (False, True, F(1, 4)),
        (True, True, F(1, 4)),
        (False, False, F(0)),
        (True, False, F(1, 2)),
    )
    first = summarize_missingness(mar)
    second = summarize_missingness(nonignorable)
    assert first[:3] == second[:3] == (F(1, 4), F(1, 4), F(1, 2))
    assert first[3:] == (F(1, 2), True)
    assert second[3:] == (F(3, 4), False)
    assert summarize_missingness(tuple(reversed(nonignorable))) == second


def test_empty_strata_and_invalid_laws_are_explicit() -> None:
    assert summarize_missingness(((True, True, F(1)),))[-1] is None
    with pytest.raises(ValueError, match="normalized"):
        summarize_missingness(((True, True, F(1, 2)),))
    with pytest.raises(ValueError, match="unique"):
        summarize_missingness(((True, True, F(1, 2)), (True, True, F(1, 2))))
    with pytest.raises(ValueError, match="normalized"):
        summarize_missingness(((True, True, F(-1)), (False, True, F(2))))
