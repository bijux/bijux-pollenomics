"""Inclusion probabilities for a declared finite adaptive sampling rule."""

from fractions import Fraction


def two_unit_inclusion(
    second_given_first: tuple[Fraction, Fraction],
) -> tuple[Fraction, Fraction]:
    """Return inclusion probabilities under a uniform first-unit design.

    The first element is the probability of adding unit 2 after unit 1 was
    selected; the second is the probability of adding unit 1 after unit 2.
    Probabilities may be functions of the first observed value, but must be
    supplied from the declared rule for the specific fixed population.
    """
    if (
        not isinstance(second_given_first, tuple)
        or len(second_given_first) != 2
        or any(type(p) is not Fraction or not 0 <= p <= 1 for p in second_given_first)
    ):
        raise ValueError("two exact conditional selection probabilities required")
    after_first, after_second = second_given_first
    return (1 + after_second) / 2, (1 + after_first) / 2
