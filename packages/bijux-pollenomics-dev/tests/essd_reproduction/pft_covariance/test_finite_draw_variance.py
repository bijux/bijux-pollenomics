"""Exact controls for the finite equal-weight bounded variance bound."""

from fractions import Fraction

import pytest


def sharp_population_bound(values: list[Fraction]) -> Fraction:
    count = len(values)
    if not count or any(not 0 <= value <= 1 for value in values):
        raise ValueError("Expected nonempty unit-interval draws")
    mean = sum(values, Fraction()) / count
    total = count * mean
    whole = total.numerator // total.denominator
    remainder = total - whole
    return (whole + remainder * remainder) / count - mean * mean


def test_nonintegral_mean_attains_strict_improvement() -> None:
    values = [Fraction(1), Fraction(1, 2), Fraction(0)]
    assert sharp_population_bound(values) == Fraction(1, 6)
    assert sharp_population_bound(values) < Fraction(1, 4)
    assert sharp_population_bound(values) * Fraction(3, 2) == Fraction(1, 4)


def test_integral_means_one_draw_and_endpoints() -> None:
    assert sharp_population_bound([Fraction(1), Fraction(1), Fraction(0)]) == Fraction(
        2, 9
    )
    assert sharp_population_bound([Fraction(1, 2)]) == 0
    assert sharp_population_bound([Fraction(0)] * 3) == 0
    assert sharp_population_bound([Fraction(1)] * 3) == 0


def test_unequal_weighted_law_is_not_an_equal_draw_certificate() -> None:
    mean = Fraction(1, 4)
    weighted_variance = mean * (1 - mean)
    equal_two_draw_bound = (Fraction(1, 2) ** 2) / 2 - mean * mean
    assert weighted_variance == Fraction(3, 16)
    assert equal_two_draw_bound == Fraction(1, 16)
    assert weighted_variance > equal_two_draw_bound


def test_bound_rejects_empty_or_out_of_range_draws() -> None:
    for values in ([], [Fraction(-1, 10)], [Fraction(11, 10)]):
        with pytest.raises(ValueError, match="nonempty unit-interval draws"):
            sharp_population_bound(values)


def test_lattice_bound_is_sharp_for_all_small_draw_populations() -> None:
    from itertools import product

    for denominator in range(1, 5):
        for count in range(1, 5):
            maxima: dict[Fraction, Fraction] = {}
            for numerators in product(range(denominator + 1), repeat=count):
                values = [Fraction(value, denominator) for value in numerators]
                mean = sum(values, Fraction()) / count
                variance = (
                    sum(((value - mean) ** 2 for value in values), Fraction()) / count
                )
                maxima[mean] = max(maxima.get(mean, Fraction()), variance)
                assert variance <= sharp_population_bound(values)
            for mean, maximum in maxima.items():
                total = count * mean
                whole = total.numerator // total.denominator
                remainder = total - whole
                assert maximum == (whole + remainder**2) / count - mean**2
