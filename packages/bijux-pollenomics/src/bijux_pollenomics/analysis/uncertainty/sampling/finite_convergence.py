"""Exact controls for finite-chain contraction and sampling couplings."""

from fractions import Fraction


def _unit(value: object) -> bool:
    return type(value) is Fraction and 0 <= value <= 1


def binary_chain(a: Fraction, b: Fraction) -> tuple[Fraction, Fraction]:
    """Return stationary probability of state 1 and TV contraction coefficient.

    The chain has rows (1−a,a) and (b,1−b); nonergodic cases are refused.
    """
    if not _unit(a) or not _unit(b) or a == 0 or b == 0 or a + b == 2:
        raise ValueError("an irreducible aperiodic binary chain is required")
    return a / (a + b), abs(1 - a - b)


def burn_in(a: Fraction, b: Fraction, tolerance: Fraction, limit: int = 10000) -> int:
    """Find a conservative TV burn-in using the exact Dobrushin bound."""
    _, delta = binary_chain(a, b)
    if type(tolerance) is not Fraction or not 0 < tolerance <= 1:
        raise ValueError("a positive unit tolerance is required")
    if type(limit) is not int or limit < 0:
        raise ValueError("a nonnegative integer iteration budget is required")
    bound = Fraction(1)
    for n in range(limit + 1):
        if bound <= tolerance:
            return n
        bound *= delta
    raise ValueError("iteration budget does not certify requested tolerance")


def coupling_bounds(
    joint: tuple[Fraction, Fraction, Fraction, Fraction],
) -> tuple[Fraction, Fraction]:
    """Return exact TV and disagreement for (00,01,10,11) joint masses."""
    if (
        not isinstance(joint, tuple)
        or len(joint) != 4
        or any(not _unit(p) for p in joint)
        or sum(joint, Fraction()) != 1
    ):
        raise ValueError("four exact normalized joint probabilities are required")
    p00, p01, p10, p11 = joint
    total_variation = abs((p10 + p11) - (p01 + p11))
    return total_variation, p01 + p10


def uniform_dyadic_w1(n: int) -> Fraction:
    """Exact W1 between a dyadic iterate from zero and uniform [0,1]."""
    if type(n) is not int or not 0 <= n <= 10000:
        raise ValueError("a nonnegative supported iteration count is required")
    return Fraction(1, 2 ** (n + 1))


def coupling_contraction_bound(
    rate: Fraction, n: int, initial_bound: Fraction
) -> Fraction:
    """Bound a declared shared-noise coupling when its distance contracts strictly."""
    if (
        type(rate) is not Fraction
        or not 0 <= rate < 1
        or type(n) is not int
        or not 0 <= n <= 10000
        or type(initial_bound) is not Fraction
        or initial_bound < 0
    ):
        raise ValueError("strict contraction and finite exact inputs are required")
    return rate**n * initial_bound
