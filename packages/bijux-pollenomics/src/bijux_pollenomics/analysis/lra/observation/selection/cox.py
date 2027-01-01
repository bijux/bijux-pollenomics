"""Conditional finite-cell Cox likelihood with an explicit latent cover field."""

from dataclasses import dataclass
from fractions import Fraction
from math import exp, isfinite, lgamma, log


@dataclass(frozen=True, slots=True)
class State:
    """A latent cover field and log-intensity parameters on covariate cells."""

    a: Fraction
    b: Fraction
    alpha: Fraction
    beta: Fraction
    gamma: Fraction

    def cover(self, g: Fraction) -> Fraction:
        return self.a + self.b * g

    def log_intensity(self, g: Fraction) -> Fraction:
        return self.alpha + self.beta * self.cover(g) + self.gamma * g

    def equivalent(self, a: Fraction, b: Fraction, beta: Fraction) -> "State":
        """Change cover and selection coefficients without changing intensity."""
        return State(
            a,
            b,
            self.alpha + self.beta * self.a - beta * a,
            beta,
            self.gamma + self.beta * self.b - beta * b,
        )


def _numeric(value: Fraction, *, positive: bool = False) -> float:
    """Reject exact values that cannot be represented in this calculation."""
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError("input exceeds numerical range") from exc
    if not isfinite(result) or (positive and result <= 0):
        raise ValueError("input exceeds numerical range")
    return result


def posterior(
    states: tuple[State, ...],
    prior: tuple[Fraction, ...],
    covariates: tuple[Fraction, ...],
    areas: tuple[Fraction, ...],
    counts: tuple[int, ...],
    pollen: tuple[tuple[int, int], ...],
    *,
    include_selection: bool = True,
) -> tuple[float, ...]:
    """Normalize a finite latent-state posterior given counts and pollen.

    The pollen pair in each cell is (successes, trials). When selection is
    omitted, the original prior is used conditional on locations, which is the
    stated non-preferential comparator, not the Cox conditional distribution.
    """
    n = len(covariates)
    if (
        not states
        or len(states) != len(prior)
        or any(type(p) is not Fraction or p <= 0 for p in prior)
        or sum(prior, Fraction()) != 1
        or n == 0
        or len(areas) != n
        or len(counts) != n
        or len(pollen) != n
        or any(type(g) is not Fraction for g in covariates)
        or any(type(a) is not Fraction or a <= 0 for a in areas)
        or any(type(c) is not int or c < 0 for c in counts)
        or any(
            type(k) is not int or type(m) is not int or k < 0 or m < k
            for k, m in pollen
        )
        or any(
            count == 0 and m > 0 for count, (_, m) in zip(counts, pollen, strict=True)
        )
    ):
        raise ValueError(
            "a normalized prior and aligned valid cell observations are required"
        )
    weights = []
    for state, probability in zip(states, prior, strict=True):
        weight = log(_numeric(probability, positive=True))
        for g, area, count, (k, m) in zip(
            covariates, areas, counts, pollen, strict=True
        ):
            cover = state.cover(g)
            if not 0 <= cover <= 1:
                raise ValueError("latent cover must be in the unit interval")
            if (cover == 0 and k > 0) or (cover == 1 and m > k):
                weight = float("-inf")
                break
            weight += lgamma(m + 1) - lgamma(k + 1) - lgamma(m - k + 1)
            if k:
                weight += k * log(_numeric(cover, positive=True))
            if m > k:
                weight += (m - k) * log(_numeric(1 - cover, positive=True))
            if include_selection:
                eta = _numeric(state.log_intensity(g))
                try:
                    expected = _numeric(area, positive=True) * exp(eta)
                except OverflowError as exc:
                    raise ValueError("intensity exceeds numerical range") from exc
                if not isfinite(expected):
                    raise ValueError("intensity exceeds numerical range")
                weight += (
                    count * (log(_numeric(area, positive=True)) + eta)
                    - expected
                    - lgamma(count + 1)
                )
        weights.append(weight)
    largest = max(weights)
    if largest == float("-inf"):
        raise ValueError(
            "observations have zero probability under every admitted state"
        )
    scaled = tuple(exp(w - largest) for w in weights)
    total = sum(scaled)
    return tuple(w / total for w in scaled)
