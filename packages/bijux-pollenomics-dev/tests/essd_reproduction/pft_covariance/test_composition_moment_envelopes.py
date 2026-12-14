"""Check the exact normalized boundary for the synthetic moment envelope."""

from fractions import Fraction
from itertools import product


def test_closed_finite_witness_reaches_the_uniform_error_boundary() -> None:
    atoms = [
        (7, (2, 2, 0, 0, 0)),
        (7, (0, 2, 2, 0, 0)),
        (7, (0, 0, 2, 2, 0)),
        (7, (0, 0, 0, 2, 2)),
        (7, (2, 0, 0, 0, 2)),
        (4, (1, 2, 1, 0, 0)),
        (4, (0, 1, 2, 1, 0)),
        (4, (0, 0, 1, 2, 1)),
        (4, (1, 0, 0, 1, 2)),
        (4, (2, 1, 0, 0, 1)),
    ]
    target = [
        [5, 3, 0, 0, 3],
        [3, 5, 3, 0, 0],
        [0, 3, 5, 3, 0],
        [0, 0, 3, 5, 3],
        [3, 0, 0, 3, 5],
    ]
    assert sum(weight for weight, _ in atoms) == 55
    assert all(
        sum(vector) == 4 and all(value >= 0 for value in vector) for _, vector in atoms
    )
    means = [
        sum(Fraction(weight * vector[i], 55 * 4) for weight, vector in atoms)
        for i in range(5)
    ]
    assert means == [Fraction(1, 5)] * 5
    moments = [
        [
            sum(
                Fraction(weight * vector[i] * vector[j], 55 * 16)
                for weight, vector in atoms
            )
            for j in range(5)
        ]
        for i in range(5)
    ]
    assert all(sum(row) == Fraction(1, 5) for row in moments)
    errors = [
        abs(moments[i][j] - Fraction(target[i][j], 55))
        for i, j in product(range(5), repeat=2)
    ]
    assert max(errors) == Fraction(1, 220)
    assert max(errors) > Fraction(1, 221)
