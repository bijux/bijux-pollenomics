"""Certify a finite expected-information design comparison without log error."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.design_information import (
    BinaryDesign,
    optimal_binary_designs,
)


def test_prior_reversal_ties_and_uninformative_design() -> None:
    a = BinaryDesign("first", F(1, 2), F(1))
    b = BinaryDesign("second", F(1, 4), F(1))
    none = BinaryDesign("constant", F(0), F(0))
    assert optimal_binary_designs((a, b, none), F(1)) == ("first",)
    assert optimal_binary_designs(
        (
            BinaryDesign("first", F(1, 4), F(1)),
            BinaryDesign("second", F(1, 2), F(1)),
            none,
        ),
        F(1),
    ) == ("second",)
    assert optimal_binary_designs(
        (a, BinaryDesign("second", F(1, 2), F(1)), none), F(1)
    ) == ("first", "second")
    assert optimal_binary_designs((a, b, none), F(0)) == ("constant",)


def test_invalid_or_infeasible_candidates_are_refused() -> None:
    with pytest.raises(ValueError, match="No admissible"):
        optimal_binary_designs((BinaryDesign("costly", F(1, 2), F(2)),), F(1))
    with pytest.raises(ValueError, match="probability"):
        optimal_binary_designs((BinaryDesign("bad", F(2), F(0)),), F(1))
