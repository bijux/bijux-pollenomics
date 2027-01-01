"""Exact checks for a bounded rational response and its finite fibers."""

from fractions import Fraction


def require_rational_model(model: str) -> None:
    """Refuse unsupported physical or transcendental response models."""
    if model != "synthetic_squared_fraction":
        raise ValueError("response model is not certified")


def response(x: Fraction, *, model: str = "synthetic_squared_fraction") -> Fraction:
    """Evaluate x²/(1+x²) on the declared nonnegative cover interval."""
    require_rational_model(model)
    if type(x) is not Fraction or not 0 <= x <= 1:
        raise ValueError("cover must be a rational number in [0, 1]")
    return x * x / (1 + x * x)


def check_upper_certificate(square_weight: Fraction, product_weight: Fraction) -> bool:
    """Check 1-x = a(1-x)² + b*x*(1-x), with nonnegative weights."""
    if any(type(v) is not Fraction or v < 0 for v in (square_weight, product_weight)):
        return False
    return (
        square_weight == 1
        and -2 * square_weight + product_weight == -1
        and square_weight - product_weight == 0
    )


def check_response_bound(weight: Fraction) -> bool:
    """Check 1/4-x² = weight*(1/5-4*x²/5) coefficientwise."""
    return (
        type(weight) is Fraction
        and weight >= 0
        and weight / 5 == Fraction(1, 4)
        and 4 * weight / 5 == 1
    )


def same_fiber(x: Fraction, other: Fraction) -> bool:
    """Check exact equality in the positive-denominator observation model."""
    return response(x) == response(other)
