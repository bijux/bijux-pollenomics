"""Exact fiber counts for a synthetic cusp normal form."""

from fractions import Fraction


def fiber_multiplicities(u: Fraction, w: Fraction) -> tuple[int, ...]:
    """Return the multiplicities of the distinct real roots of v³ + uv − w."""
    if not isinstance(u, Fraction) or not isinstance(w, Fraction):
        raise ValueError("coordinates must be exact fractions")
    discriminant = -4 * u**3 - 27 * w**2
    if discriminant > 0:
        return (1, 1, 1)
    if discriminant < 0:
        return (1,)
    if u == w == 0:
        return (3,)
    return (1, 2)


def fold_coordinates(t: Fraction) -> tuple[Fraction, Fraction]:
    """Parametrize the critical values by the repeated source root."""
    if not isinstance(t, Fraction):
        raise ValueError("parameter must be an exact fraction")
    return (-3 * t**2, -2 * t**3)


def branch_svg() -> str:
    """Draw exact rational samples from both branches of the critical curve."""
    points = []
    for k in range(-16, 17):
        u, w = fold_coordinates(Fraction(k, 16))
        x = 40 + float(u + 3) * 80
        y = 180 - float(w + 2) * 35
        points.append(f"{x:.3f},{y:.3f}")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200" '
        'role="img" aria-label="Synthetic cusp critical values">'
        '<path d="M40 110H290 M280 180V20" fill="none" stroke="black"/>'
        f'<polyline points="{" ".join(points)}" fill="none" stroke="#245f99"/>'
        '<text x="220" y="196">u</text><text x="285" y="25">w</text>'
        '<text x="38" y="125">−3</text><text x="282" y="125">0</text>'
        '<text x="282" y="42">2</text><text x="282" y="180">−2</text>'
        '<text x="100" y="104">3 roots</text><text x="120" y="48">1 root</text>'
        '<text x="42" y="16">Fold: (u, w) = (−3t², −2t³)</text></svg>'
    )
