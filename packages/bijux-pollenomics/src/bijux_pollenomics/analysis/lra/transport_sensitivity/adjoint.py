"""Exact adjoint and coupled wind controls for stated synthetic operators."""

from fractions import Fraction

Vector = tuple[Fraction, Fraction]


def _vector(value: Vector) -> None:
    if (
        not isinstance(value, tuple)
        or len(value) != 2
        or any(type(x) is not Fraction for x in value)
    ):
        raise ValueError("two exact coordinates required")


def forward(source: Vector) -> Vector:
    """Solve [[2,1],[0,1]] u = source exactly."""
    _vector(source)
    return (source[0] - source[1]) / 2, source[1]


def adjoint(receiver: Vector) -> Vector:
    """Solve the transpose system Lᵀ p = receiver exactly."""
    _vector(receiver)
    return receiver[0] / 2, receiver[1] - receiver[0] / 2


def response(source: Vector, receiver: Vector) -> Fraction:
    """Evaluate the receiver on the independently solved forward state."""
    _vector(receiver)
    u = forward(source)
    return u[0] * receiver[0] + u[1] * receiver[1]


def wind_coupling_bound(
    duration: Fraction, lipschitz: Fraction, drift_limit: Fraction | None
) -> Fraction:
    """Bound expected response change when paired drifts differ by at most drift_limit."""
    if any(type(x) is not Fraction or x < 0 for x in (duration, lipschitz)):
        raise ValueError("nonnegative exact duration and Lipschitz constant required")
    if type(drift_limit) is not Fraction or drift_limit < 0:
        raise ValueError("a finite nonnegative drift-difference bound is required")
    return duration * lipschitz * drift_limit


def dirichlet_forward(source: Vector) -> Vector:
    """Solve the two-interior-node centered discretization with spacing 1/3."""
    _vector(source)
    a, b = source
    return (19 * a + 9 * b) / 280, (9 * a + 19 * b) / 280
