"""Exact taxon-order sensitivity of the historical diagonal-PPE REVEALS loop."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import lcm


@dataclass(frozen=True)
class SiteOrderTerms:
    """Per-site variance intercepts and ordered pair contributions."""

    taxa: tuple[str, ...]
    leading_variance: tuple[Fraction, ...]
    previous_row: tuple[Fraction, ...]
    sensitivity: tuple[Fraction, ...]

    def marginal_variances(self, order: Sequence[int]) -> tuple[Fraction, ...]:
        """Evaluate the source loop and return values on the original taxon axis."""
        if sorted(order) != list(range(len(self.taxa))):
            raise ValueError("Historical REVEALS order must permute the entire axis")
        variance = [Fraction()] * len(order)
        prefix = Fraction()
        for index in order:
            variance[index] = (
                self.leading_variance[index] + self.sensitivity[index] * prefix
            )
            prefix += self.previous_row[index]
        return tuple(variance)


@dataclass(frozen=True)
class CommonOrderRange:
    """Attained extrema of the sum of marginal variances across labelled sites."""

    minimum_order: tuple[str, ...]
    maximum_order: tuple[str, ...]
    minimum: Fraction
    maximum: Fraction


def historical_site_terms(
    taxa: Sequence[str],
    counts: Sequence[int],
    productivity: Sequence[Fraction],
    deposition: Sequence[Fraction],
    covariance: Sequence[Sequence[Fraction]],
) -> SiteOrderTerms:
    """Derive the cumulative off-diagonal increment on the admitted axis."""
    size = len(taxa)
    if (
        not 2 <= size <= 12
        or any(not name.strip() for name in taxa)
        or len(set(taxa)) != size
        or len(counts) != size
        or len(productivity) != size
        or len(deposition) != size
        or len(covariance) != size
        or any(len(row) != size for row in covariance)
    ):
        raise ValueError("Historical REVEALS taxon axes must agree")
    if any(type(count) is not int or count <= 0 for count in counts):
        raise ValueError("Historical order comparison requires positive integer counts")
    if any(value <= 0 for value in (*productivity, *deposition)):
        raise ValueError(
            "Historical order comparison requires positive response factors"
        )
    if any(
        (value != 0 if i != j else value < 0)
        for i, row in enumerate(covariance)
        for j, value in enumerate(row)
    ):
        raise ValueError("Historical order comparison requires diagonal PPE covariance")
    effort = sum(counts)
    pollen = [Fraction(count, effort) for count in counts]
    adjusted = [
        value / (ppe * kernel)
        for value, ppe, kernel in zip(pollen, productivity, deposition, strict=True)
    ]
    total = sum(adjusted, Fraction())
    relative = [(1 - q) / (effort * q) + covariance[i][i] for i, q in enumerate(pollen)]
    # A diagonal PPE covariance leaves only multinomial cross-taxon terms.
    # Row i contributes -a_i*(total-a_i)/effort to the cumulative source loop.
    magnitude = [value * (total - value) / effort for value in adjusted]
    derivative = [2 * value / total**3 for value in adjusted]
    total_variance = sum(
        (x**2 * r for x, r in zip(adjusted, relative, strict=True)), Fraction()
    ) - sum(magnitude)
    leading = [
        (value / total) ** 2 * (rel + total_variance / total**2) + row * slope
        for value, rel, row, slope in zip(
            adjusted, relative, magnitude, derivative, strict=True
        )
    ]
    return SiteOrderTerms(
        tuple(taxa), tuple(leading), tuple(magnitude), tuple(derivative)
    )


def common_order_range(sites: Sequence[SiteOrderTerms]) -> CommonOrderRange:
    """Enumerate exact prefix sets while selecting one order for every site.

    If taxon i is appended to prefix S, its new cost is the sum of all edges
    j→i with j in S. Future increments depend on S, so retaining the smallest
    and largest accumulated value per set preserves both global optima.
    """
    if not sites or any(site.taxa != sites[0].taxa for site in sites):
        raise ValueError(
            "Common-order calculation requires the same labelled taxon axis"
        )
    taxa = sites[0].taxa
    size = len(taxa)
    if not 2 <= size <= 12:
        raise ValueError("Common-order calculation requires two to twelve taxa")
    cost = [
        [
            sum(
                (site.previous_row[j] * site.sensitivity[i] for site in sites),
                Fraction(),
            )
            for j in range(size)
        ]
        for i in range(size)
    ]
    scale = lcm(*(value.denominator for row in cost for value in row))
    edges = [[int(value * scale) for value in row] for row in cost]
    states = 1 << size
    increments = [[0] * states for _ in taxa]
    minimum = [0] * states
    maximum = [0] * states
    minimum_last = [0] * states
    maximum_last = [0] * states
    for mask in range(1, states):
        bit = mask & -mask
        index = bit.bit_length() - 1
        for i, incoming in enumerate(increments):
            incoming[mask] = incoming[mask ^ bit] + edges[i][index]
        candidates = [(i, mask ^ (1 << i)) for i in range(size) if mask & (1 << i)]
        minimum[mask], minimum_last[mask] = min(
            (minimum[prefix] + increments[i][prefix], i) for i, prefix in candidates
        )
        maximum[mask], maximum_last[mask] = max(
            (maximum[prefix] + increments[i][prefix], i) for i, prefix in candidates
        )

    def order(last: list[int]) -> tuple[str, ...]:
        mask = states - 1
        sequence = []
        while mask:
            index = last[mask]
            sequence.append(taxa[index])
            mask ^= 1 << index
        return tuple(reversed(sequence))

    constant = sum(
        (value for site in sites for value in site.leading_variance), Fraction()
    )
    return CommonOrderRange(
        order(minimum_last),
        order(maximum_last),
        constant + Fraction(minimum[-1], scale),
        constant + Fraction(maximum[-1], scale),
    )
