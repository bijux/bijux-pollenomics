"""Exact finite receiver-span projection with redundant kernels."""

from fractions import Fraction

Vector = tuple[Fraction, ...]


def dot(left: Vector, right: Vector) -> Fraction:
    """Return the exact Euclidean inner product on matching finite vectors."""
    if (
        not left
        or len(left) != len(right)
        or any(not isinstance(x, Fraction) for x in (*left, *right))
    ):
        raise ValueError("nonempty matching exact vectors required")
    return sum((a * b for a, b in zip(left, right, strict=True)), Fraction(0))


def projection_residual(target: Vector, receivers: tuple[Vector, ...]) -> Vector:
    """Project onto the closed span, dropping exact dependent receivers."""
    if not receivers:
        raise ValueError("at least one declared receiver is required")
    basis: list[Vector] = []
    for receiver in receivers:
        dot(target, receiver)
        v = receiver
        for b in basis:
            scale = dot(v, b) / dot(b, b)
            v = tuple(x - scale * y for x, y in zip(v, b, strict=True))
        if dot(v, v) > 0:
            basis.append(v)
    residual = target
    for b in basis:
        scale = dot(residual, b) / dot(b, b)
        residual = tuple(x - scale * y for x, y in zip(residual, b, strict=True))
    return residual


def squared_worst_error(
    target: Vector, receivers: tuple[Vector, ...], radius: Fraction
) -> Fraction:
    """Return squared minimax error over a centered Euclidean ball."""
    if not isinstance(radius, Fraction) or radius < 0:
        raise ValueError("radius must be a nonnegative exact fraction")
    residual = projection_residual(target, receivers)
    return radius**2 * dot(residual, residual)
