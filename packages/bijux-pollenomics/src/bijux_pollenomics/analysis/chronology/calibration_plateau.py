"""Local synthetic radiocarbon likelihoods near a calibration plateau."""

from fractions import Fraction
from math import exp, isfinite, log


def _exact_local_mean(age_offset: float, coefficient: float, order: int) -> Fraction:
    """Evaluate the binary floating-point inputs without intermediate rounding."""
    if (
        type(order) is not int
        or not 1 <= order <= 1024
        or not isfinite(age_offset)
        or not isfinite(coefficient)
        or coefficient == 0
    ):
        raise ValueError(
            "Finite inputs, a nonzero coefficient and order 1–1024 are required"
        )
    return Fraction(age_offset) ** order * Fraction(coefficient)


def local_mean(age_offset: float, coefficient: float, order: int) -> float:
    """Evaluate a specified local power-law calibration relative to its centre."""
    exact = _exact_local_mean(age_offset, coefficient, order)
    try:
        result = float(exact)
    except OverflowError as exc:
        raise ValueError(
            "The calibration value is outside the finite numerical range"
        ) from exc
    if not isfinite(result) or (exact != 0 and result == 0):
        raise ValueError("The calibration value is outside the finite numerical range")
    return result


def relative_likelihood(
    age_offset: float,
    observed_offset: float,
    noise_sd: float,
    coefficient: float,
    order: int,
) -> float:
    """Scale the Gaussian likelihood by its zero-residual value.

    Zero residual may be unattainable for the specified calibration model,
    so the returned likelihood need not attain one over the age domain.
    """
    if not isfinite(observed_offset) or not isfinite(noise_sd) or noise_sd <= 0:
        raise ValueError("A finite observation and positive noise scale are required")
    mean = _exact_local_mean(age_offset, coefficient, order)
    residual = (Fraction(observed_offset) - mean) / Fraction(noise_sd)
    if abs(residual) > 40:
        return 0.0
    return exp(-0.5 * float(residual) ** 2)


def local_age_scale(
    noise_sd: float, replicates: int, coefficient: float, order: int
) -> float:
    """Width scale of the exact local power model under independent replicates."""
    _exact_local_mean(0.0, coefficient, order)
    if (
        not isfinite(noise_sd)
        or noise_sd <= 0
        or type(replicates) is not int
        or replicates <= 0
    ):
        raise ValueError(
            "Positive finite noise and a positive integer replicate count are required"
        )
    exponent = (log(noise_sd) - log(abs(coefficient)) - log(replicates) / 2) / order
    try:
        result = exp(exponent)
    except OverflowError as exc:
        raise ValueError("The age scale is outside the finite numerical range") from exc
    if not isfinite(result) or result == 0:
        raise ValueError("The age scale is outside the finite numerical range")
    return result


def synthetic_likelihood_svg() -> str:
    """Generate a reproducible likelihood plot for the two-branch quadratic case."""
    points = []
    for index in range(201):
        age = -2.0 + index * 0.02
        likelihood = relative_likelihood(age, 1.0, 0.25, 1.0, 2)
        points.append(f"{40 + index * 2:.1f},{220 - likelihood * 180:.3f}")
    joined = " ".join(points)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="270" '
        'viewBox="0 0 480 270" role="img" aria-label="Synthetic quadratic calibration likelihood">\n'
        '<rect width="480" height="270" fill="white"/>\n'
        '<path d="M40 30 V220 H440" fill="none" stroke="black"/>\n'
        f'<polyline points="{joined}" fill="none" stroke="#174a8b" stroke-width="2"/>\n'
        '<text x="150" y="250" font-size="14">Age offset (synthetic units)</text>\n'
        '<text x="46" y="24" font-size="14">Relative likelihood</text>\n'
        '<text x="36" y="238" font-size="12">−2</text><text x="236" y="238" font-size="12">0</text>'
        '<text x="435" y="238" font-size="12">2</text>\n</svg>\n'
    )


if __name__ == "__main__":
    print(synthetic_likelihood_svg(), end="")
