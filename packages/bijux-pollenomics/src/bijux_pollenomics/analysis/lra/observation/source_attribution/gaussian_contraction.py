"""Finite Gaussian controls for a synthetic national linear functional."""

from fractions import Fraction


def posterior_variance(
    prior: tuple[Fraction, Fraction],
    coefficients: tuple[Fraction, Fraction],
    observations: tuple[tuple[int, Fraction], ...],
) -> Fraction:
    """Evaluate the variance with independent coordinate receivers and noise."""
    if len(prior) != 2 or len(coefficients) != 2:
        raise ValueError("the prior and functional must have two coordinates")
    if any(not isinstance(x, Fraction) for x in (*prior, *coefficients)):
        raise ValueError("prior variances and coefficients must be exact fractions")
    if any(x <= 0 for x in prior):
        raise ValueError("prior variances must be positive")
    precision = [1 / p for p in prior]
    for axis, noise in observations:
        if type(axis) is not int or axis not in (0, 1):
            raise ValueError("receiver axis must be 0 or 1")
        if not isinstance(noise, Fraction) or noise <= 0:
            raise ValueError("noise variance must be a positive exact fraction")
        precision[axis] += 1 / noise
    return sum((coefficients[i] ** 2 / precision[i] for i in range(2)), Fraction(0))


def shared_noise_variance(count: int) -> Fraction:
    """True variance for repeated copies of X + U with one shared noise U."""
    if type(count) is not int or count < 0:
        raise ValueError("count must be a nonnegative integer")
    return Fraction(1) if count == 0 else Fraction(1, 2)


def uncertainty_svg() -> str:
    """Plot exact model and shared-noise control values for 0–10 receivers."""
    independent: list[str] = []
    shared: list[str] = []
    for n in range(11):
        p = posterior_variance(
            (Fraction(1), Fraction(1)),
            (Fraction(1), Fraction(0)),
            ((0, Fraction(1)),) * n,
        )
        for points, value in ((independent, p), (shared, shared_noise_variance(n))):
            points.append(f"{40 + 24 * n},{180 - float(value) * 140:.3f}")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 210" '
        'role="img" aria-label="Synthetic posterior variance by receiver count">'
        '<path d="M40 35V180H290" fill="none" stroke="black"/>'
        f'<polyline points="{" ".join(independent)}" fill="none" stroke="#245f99"/>'
        f'<polyline points="{" ".join(shared)}" fill="none" stroke="#a34129"/>'
        '<text x="42" y="17">Posterior variance (prior variance = 1)</text>'
        '<text x="100" y="203">Receiver count</text>'
        '<text x="22" y="44">1</text><text x="22" y="183">0</text>'
        '<text x="38" y="194">0</text><text x="273" y="194">10</text>'
        '<text x="130" y="48" fill="#245f99">independent noise</text>'
        '<text x="130" y="63" fill="#a34129">shared noise</text></svg>'
    )
