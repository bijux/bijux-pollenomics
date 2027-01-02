"""Exact omission probabilities under explicitly distinct owner sampling laws."""

from fractions import Fraction
from math import comb


def independent_omission(probability: Fraction, draws: int) -> Fraction:
    """Chance of never choosing an owner in independent draws with replacement."""
    if type(probability) is not Fraction or not 0 <= probability <= 1:
        raise ValueError("owner probability must be an exact fraction in [0,1]")
    if type(draws) is not int or draws < 0:
        raise ValueError("draw count must be a nonnegative integer")
    return (1 - probability) ** draws


def uniform_without_replacement(owners: int, draws: int) -> Fraction:
    """Chance of omitting one owner in a uniform ordered draw without replacement."""
    if (
        type(owners) is not int
        or owners < 1
        or type(draws) is not int
        or not 0 <= draws <= owners
    ):
        raise ValueError(
            "positive owner count and feasible integer draw count required"
        )
    return (
        Fraction(comb(owners - 1, draws), comb(owners, draws))
        if draws < owners
        else Fraction()
    )
