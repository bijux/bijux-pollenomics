"""Independent exact controls for the synthetic five-taxon moment example."""

from fractions import Fraction
from itertools import product


def test_five_taxon_counterexample_exact_matrix_certificates() -> None:
    numerator = [
        [5, 3, 0, 0, 3],
        [3, 5, 3, 0, 0],
        [0, 3, 5, 3, 0],
        [0, 0, 3, 5, 3],
        [3, 0, 0, 3, 5],
    ]
    horn = [
        [1, -1, 1, 1, -1],
        [-1, 1, -1, 1, 1],
        [1, -1, 1, -1, 1],
        [1, 1, -1, 1, -1],
        [-1, 1, 1, -1, 1],
    ]
    covariance = [[5 * value - 11 for value in row] for row in numerator]
    lower: list[list[Fraction | int]] = [
        [Fraction(1), 0, 0, 0, 0],
        [Fraction(2, 7), 1, 0, 0, 0],
        [Fraction(-11, 14), Fraction(5, 9), 1, 0, 0],
        [Fraction(-11, 14), Fraction(-11, 18), Fraction(-1, 5), 1, 0],
        [Fraction(2, 7), Fraction(-17, 18), Fraction(-4, 5), -1, 1],
    ]
    diagonal: list[Fraction | int] = [
        Fraction(14),
        Fraction(90, 7),
        Fraction(25, 18),
        Fraction(1, 2),
        0,
    ]
    assert [sum(row) for row in numerator] == [11] * 5
    assert [sum(row) for row in covariance] == [0] * 5
    assert sum(numerator[i][j] * horn[i][j] for i in range(5) for j in range(5)) == -5
    assert all(value >= 0 for value in diagonal)
    for i, j in product(range(5), repeat=2):
        assert (
            sum(lower[i][k] * diagonal[k] * lower[j][k] for k in range(5))
            == covariance[i][j]
        )
    assert Fraction(covariance[0][0], 275) == Fraction(14, 275) < Fraction(4, 25)
    moment_lower: list[list[Fraction | int]] = [
        [1, 0, 0, 0, 0],
        [Fraction(3, 5), 1, 0, 0, 0],
        [0, Fraction(15, 16), 1, 0, 0],
        [0, 0, Fraction(48, 35), 1, 0],
        [Fraction(3, 5), Fraction(-9, 16), Fraction(27, 35), Fraction(24, 31), 1],
    ]
    moment_diagonal = [
        Fraction(5),
        Fraction(16, 5),
        Fraction(35, 16),
        Fraction(31, 35),
        Fraction(11, 31),
    ]
    assert all(value > 0 for value in moment_diagonal)
    for i, j in product(range(5), repeat=2):
        assert (
            sum(
                moment_lower[i][k] * moment_diagonal[k] * moment_lower[j][k]
                for k in range(5)
            )
            == numerator[i][j]
        )

    # This finite control supplements the universal integer proof in Lean.
    for values in product(range(4), repeat=5):
        assert (
            sum(values[i] * horn[i][j] * values[j] for i in range(5) for j in range(5))
            >= 0
        )
