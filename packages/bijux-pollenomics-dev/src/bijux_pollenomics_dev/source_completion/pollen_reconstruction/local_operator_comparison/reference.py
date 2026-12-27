"""Independent rational solution of a declared local affine pollen mixture."""

from __future__ import annotations

from fractions import Fraction


def solve(
    counts: list[int], local: list[float], background: list[float], ratio: str
) -> dict[str, object]:
    """Solve the original closure equation and retain signed infeasibility."""
    n = [Fraction(v) for v in counts]
    a = [Fraction(str(v)) for v in local]
    c = [Fraction(str(v)) for v in background]
    lam = Fraction(ratio)
    if (
        len(n) != 2
        or len(a) != 2
        or len(c) != 2
        or any(x < 0 for x in n + c)
        or sum(n) <= 0
        or any(x <= 0 for x in a)
        or lam < 0
    ):
        raise ValueError("The independent inverse lacks valid support")
    q = [x / sum(n) for x in n]
    total = (1 + lam * sum(c[i] / a[i] for i in range(2))) / sum(
        q[i] / a[i] for i in range(2)
    )
    signed = [(total * q[i] - lam * c[i]) / a[i] for i in range(2)]
    weights = [a[i] * signed[i] + lam * c[i] for i in range(2)]
    if sum(weights) <= 0:
        raise ValueError("The independent forward denominator is not positive")
    forward = [weights[i] / sum(weights) for i in range(2)]
    residual = [forward[i] - q[i] for i in range(2)]
    positive = [max(Fraction(0), x) for x in signed]
    if sum(positive) <= 0:
        raise ValueError("The independent clipped result has zero support")
    projected = [x / sum(positive) for x in positive]
    projected_weights = [a[i] * projected[i] + lam * c[i] for i in range(2)]
    if sum(projected_weights) <= 0:
        raise ValueError("The conditioned forward denominator is not positive")
    projected_forward = [
        projected_weights[i] / sum(projected_weights) for i in range(2)
    ]
    projected_residual = [projected_forward[i] - q[i] for i in range(2)]
    return {
        "signed": signed,
        "projected": projected,
        "residual": residual,
        "forward": forward,
        "projected_forward": projected_forward,
        "projected_residual": projected_residual,
        "feasible": all(0 <= x <= 1 for x in signed),
    }
