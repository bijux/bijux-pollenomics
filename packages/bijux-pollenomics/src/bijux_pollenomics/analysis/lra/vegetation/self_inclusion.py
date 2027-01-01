"""Exact finite mean-background self-inclusion control."""

from fractions import Fraction
from itertools import product


def binary_residual_losses(n: int) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Enumerate reuse/leave-one-out squared losses and target covariances.

    The sample is n independent fair binary values, the target is the first,
    and the background is either their common mean or the other-values mean.
    """
    if type(n) is not int or not 2 <= n <= 12:
        raise ValueError("two to twelve independent binary samples required")
    reuse_loss = leave_loss = reuse_cov = leave_cov = Fraction()
    size = 2**n
    for values in product((0, 1), repeat=n):
        target = Fraction(values[0])
        reused = Fraction(sum(values), n)
        heldout = Fraction(sum(values[1:]), n - 1)
        reuse_loss += (target - reused) ** 2
        leave_loss += (target - heldout) ** 2
        reuse_cov += (target - Fraction(1, 2)) * (reused - Fraction(1, 2))
        leave_cov += (target - Fraction(1, 2)) * (heldout - Fraction(1, 2))
    return reuse_loss / size, leave_loss / size, reuse_cov / size, leave_cov / size
