"""Conditional sediment focusing and lake-wide redistribution certificates."""

from fractions import Fraction


def deposition_bounds(
    observation: Fraction, focus_low: Fraction, focus_high: Fraction
) -> tuple[Fraction, Fraction | None]:
    """Bound D in Y=fD for f in [low,high] intersected with (0,infinity).

    None is an unbounded upper endpoint; it is never a fabricated finite value.
    """
    if (
        any(type(x) is not Fraction for x in (observation, focus_low, focus_high))
        or observation < 0
        or focus_low < 0
        or focus_high <= 0
        or focus_low > focus_high
    ):
        raise ValueError(
            "nonnegative exact observation and nonempty positive focusing family required"
        )
    lower = observation / focus_high
    upper = (
        Fraction(0)
        if observation == 0
        else observation / focus_low
        if focus_low > 0
        else None
    )
    return lower, upper


def minimum_focusing_deviation(
    observation: Fraction, candidates: tuple[tuple[Fraction, Fraction], ...]
) -> tuple[Fraction, tuple[Fraction, Fraction]] | None:
    """Find min |f-1| over a complete finite set of joint (D,f) states."""
    if (
        type(observation) is not Fraction
        or observation < 0
        or not candidates
        or any(
            type(d) is not Fraction or type(f) is not Fraction or d < 0 or f <= 0
            for d, f in candidates
        )
    ):
        raise ValueError(
            "a nonnegative observation and positive joint focusing states are required"
        )
    feasible = tuple((abs(f - 1), d, f) for d, f in candidates if d * f == observation)
    if not feasible:
        return None
    deviation, deposition, focus = min(feasible)
    return deviation, (deposition, focus)


def lake_mass_balance(
    deposition: tuple[Fraction, ...],
    redistribution: tuple[Fraction, ...],
    weights: tuple[Fraction, ...],
) -> tuple[Fraction, tuple[Fraction, ...]]:
    """Check weighted zero-net redistribution and return mean and local cores."""
    if (
        not deposition
        or len(deposition) != len(redistribution)
        or len(deposition) != len(weights)
        or any(
            type(x) is not Fraction for x in (*deposition, *redistribution, *weights)
        )
        or any(x < 0 for x in deposition)
        or any(x < 0 for x in weights)
        or sum(weights, Fraction(0)) != 1
    ):
        raise ValueError("aligned exact deposits and normalized area weights required")
    local = tuple(d + r for d, r in zip(deposition, redistribution, strict=True))
    if (
        any(value < 0 for value in local)
        or sum(
            (w * r for w, r in zip(weights, redistribution, strict=True)), Fraction(0)
        )
        != 0
    ):
        raise ValueError(
            "redistribution must be nonnegative in outcome and conserve lake mass"
        )
    return sum(
        (w * d for w, d in zip(weights, deposition, strict=True)), Fraction(0)
    ), local


def synthetic_focusing_svg() -> str:
    """Render exact synthetic core accumulations and common atmospheric mean."""
    deposition = (Fraction(3), Fraction(1))
    mean, local = lake_mass_balance(
        deposition, (Fraction(-1), Fraction(1)), (Fraction(1, 2), Fraction(1, 2))
    )
    scale = 40
    bars = "".join(
        f'<rect x="{100 + 120 * i + 35 * j}" y="{180 - float(value) * scale:.1f}" width="30" height="{float(value) * scale:.1f}" fill="{color}"/>'
        for i, pair in enumerate(zip(deposition, local, strict=True))
        for j, (value, color) in enumerate(
            zip(pair, ("#346b9e", "#b34433"), strict=True)
        )
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="440" height="260" viewBox="0 0 440 260" role="img" aria-label="Synthetic local deposition and core accumulation">
<rect width="440" height="260" fill="white"/><path d="M70 25 V180 H400" stroke="black" fill="none"/>{bars}
<path d="M70 {180 - float(mean) * scale:.1f} H400" stroke="#333" stroke-dasharray="5 3"/>
<text x="90" y="205" font-size="13">core 1: D={deposition[0]}, Y={local[0]}</text><text x="235" y="205" font-size="13">core 2: D={deposition[1]}, Y={local[1]}</text>
<text x="80" y="20" font-size="13">Synthetic area-weighted mean {mean}</text>
<text x="80" y="235" font-size="13" fill="#346b9e">blue: atmospheric D</text><text x="245" y="235" font-size="13" fill="#b34433">red: core Y</text></svg>\n"""


if __name__ == "__main__":
    print(synthetic_focusing_svg(), end="")
