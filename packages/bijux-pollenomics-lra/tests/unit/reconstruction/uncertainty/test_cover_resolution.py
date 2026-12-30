"""Finite observation laws and adverse controls for two fixed cover alternatives."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
from itertools import product
from math import prod

import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.uncertainty.cover_resolution import (
    exact_cover_resolution,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.homogeneous_counting import (
    homogeneous_two_taxon_counting_set,
)


def test_exact_overlap_matches_word_population_and_bounds_affinity() -> None:
    counting = homogeneous_two_taxon_counting_set(
        [1, 3], [1, 2], [0.5, 0.25], taxon_measured=[True, True]
    )
    result = exact_cover_resolution(counting, F(1, 10), F(3, 10))
    assert result.pollen_probabilities == (F(12, 53), F(16, 49))
    laws = []
    for word in product((False, True), repeat=4):
        laws.append(
            tuple(
                prod(p if b else 1 - p for b in word)
                for p in result.pollen_probabilities
            )
        )
    assert result.minimum_equal_weight_error == sum(min(x, y) for x, y in laws) / 2
    assert (
        result.absolute_cover_error_lower_bound
        == result.minimum_equal_weight_error / 10
    )
    with localcontext() as context:
        context.prec = 60
        affinity = sum(
            (
                Decimal(x.numerator * y.numerator)
                / Decimal(x.denominator * y.denominator)
            ).sqrt()
            for x, y in laws
        )
        assert (
            Decimal.from_float(result.affinity_bounds[0])
            <= affinity
            <= Decimal.from_float(result.affinity_bounds[1])
        )
    swapped = exact_cover_resolution(counting, F(3, 10), F(1, 10))
    assert swapped.minimum_equal_weight_error == result.minimum_equal_weight_error


def test_identical_disjoint_and_increased_count() -> None:
    one = homogeneous_two_taxon_counting_set(
        [1, 0], [1, 1], [0, 0], taxon_measured=[True, True]
    )
    five = homogeneous_two_taxon_counting_set(
        [1, 4], [1, 1], [0, 0], taxon_measured=[True, True]
    )
    same = exact_cover_resolution(one, F(0), F(0))
    disjoint = exact_cover_resolution(one, F(0), F(1))
    assert (same.minimum_equal_weight_error, same.affinity_bounds) == (F(1, 2), (1, 1))
    assert (disjoint.minimum_equal_weight_error, disjoint.affinity_bounds) == (
        F(0),
        (0, 0),
    )
    assert exact_cover_resolution(five, F(0), F(1, 2)).minimum_equal_weight_error == F(
        1, 64
    )
    assert exact_cover_resolution(one, F(0), F(1, 2)).minimum_equal_weight_error == F(
        1, 4
    )
    with pytest.raises(ValidationError, match="alternatives"):
        exact_cover_resolution(five, F(0), F(11, 10))
