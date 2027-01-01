"""Sufficient extinction and persistence certificates for a bounded habitat."""

from fractions import Fraction


def barrier_certificate(
    left: Fraction, right: Fraction, growth: Fraction, loss: Fraction
) -> tuple[str, Fraction]:
    """Certify a condition for u_t=u_xx+r(x)u-u² on a pi-length interval.

    The barrier is [left*pi,right*pi], with r=-loss there and r=growth
    elsewhere. Extinction uses pi²<10; persistence uses a test function in
    one suitable component. Failure of both tests is unresolved.
    """
    if (
        any(type(v) is not Fraction for v in (left, right, growth, loss))
        or not 0 < left <= right < 1
        or growth <= 0
        or loss <= 0
    ):
        raise ValueError("ordered normalized barrier and positive exact rates required")
    if left == right:
        if growth < 1:
            return "extinction", 1 - growth
        if growth > 1:
            return "persistence", growth - 1
        return "critical_extinction", Fraction()
    longest = max(left, 1 - right)
    extinction_margin = 1 - 5 * growth * longest**2
    if extinction_margin > 0:
        return "extinction", extinction_margin
    if longest and growth > 1 / longest**2:
        return "persistence", growth - 1 / longest**2
    return "unresolved", Fraction()
