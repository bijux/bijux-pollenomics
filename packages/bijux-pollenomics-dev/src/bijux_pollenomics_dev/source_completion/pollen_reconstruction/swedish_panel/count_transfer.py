"""Exact bounded transfers of represented counts across common site roles.

The solver covers at most one within-row taxon-to-taxon transfer per bin.
It does not imply that any transfer occurred or preserve another edit model.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations

from .sensitivity import score_panel


@dataclass(frozen=True)
class Transfer:
    """One integer transfer on one represented site/bin row."""

    bin_index: int
    site_index: int
    from_taxon: int
    to_taxon: int
    grains: int


@dataclass(frozen=True)
class TransferBound:
    """A conditional exact lower bound and an attaining represented witness."""

    baseline_difference: Fraction
    minimum_reversal: int | None
    witness: tuple[Transfer, ...]
    examined_budget: int


def _term(values: Sequence[Fraction], nearest: Sequence[int]) -> Fraction:
    return sum(
        (
            abs(values[t] - values[nearest[t]])
            - abs(
                values[t] - sum((values[j] for j in range(3) if j != t), Fraction()) / 2
            )
            for t in range(3)
        ),
        Fraction(),
    )


def _validate_counts(counts: Sequence[Sequence[Sequence[int]]]) -> tuple[int, int]:
    if len(counts) != 3 or not counts[0] or not counts[0][0]:
        raise ValueError("three nonempty site axes are required")
    bins, taxa = len(counts[0]), len(counts[0][0])
    if bins > 13 or taxa > 16:
        raise ValueError("at most 13 bins and 16 taxa are supported")
    if any(
        len(site) != bins
        or any(
            len(row) != taxa
            or any(type(x) is not int or x < 0 or x >= 2**63 for x in row)
            or not 0 < sum(row) < 2**63
            for row in site
        )
        for site in counts
    ):
        raise ValueError("counts require common, nonnegative, positive-total rows")
    return bins, taxa


def apply_transfers(
    counts: Sequence[Sequence[Sequence[int]]], transfers: Sequence[Transfer]
) -> list[list[list[int]]]:
    """Copy the input and apply valid, distinct-bin transfers without changing totals."""
    _validate_counts(counts)
    result = [[list(row) for row in site] for site in counts]
    seen: set[int] = set()
    for transfer in transfers:
        if (
            type(transfer.bin_index) is not int
            or type(transfer.site_index) is not int
            or type(transfer.from_taxon) is not int
            or type(transfer.to_taxon) is not int
            or type(transfer.grains) is not int
            or transfer.grains <= 0
            or transfer.bin_index in seen
            or transfer.site_index not in range(3)
            or transfer.bin_index not in range(len(result[0]))
            or transfer.from_taxon not in range(len(result[0][0]))
            or transfer.to_taxon not in range(len(result[0][0]))
            or transfer.from_taxon == transfer.to_taxon
        ):
            raise ValueError("invalid or repeated-bin transfer")
        row = result[transfer.site_index][transfer.bin_index]
        if row[transfer.from_taxon] < transfer.grains:
            raise ValueError("transfer exceeds represented count")
        row[transfer.from_taxon] -= transfer.grains
        row[transfer.to_taxon] += transfer.grains
        seen.add(transfer.bin_index)
    return result


def minimum_reversal(
    counts: Sequence[Sequence[Sequence[int]]], nearest: Sequence[int], budget: int
) -> TransferBound:
    """Find the first strict MAE reversal through a finite integer budget.

    An exact per-bin optimum is combined by cost using dynamic programming;
    exhaustive transfers are restricted to one changed row and two taxa per
    bin. Inputs, donor assignments and fixed bin identities are caller premises.
    Runtime grows with sites, bins, taxa and the square of the chosen budget.
    """
    if type(budget) is not int or not 0 <= budget <= 500:
        raise ValueError("budget must be an integer from 0 through 500")
    bins, taxa = _validate_counts(counts)
    score = score_panel(counts, nearest, tuple(range(taxa)))
    baseline = score.nearest - score.training_mean
    if baseline >= 0:
        raise ValueError("baseline must have a strict nearest-site advantage")
    # Work in the unnormalised score; one positive constant normalises all bins.
    states: dict[int, tuple[Fraction, tuple[Transfer, ...]]] = {0: (Fraction(), ())}
    for bi in range(bins):
        totals = [sum(counts[i][bi]) for i in range(3)]
        x = [
            [Fraction(counts[i][bi][j], totals[i]) for j in range(taxa)]
            for i in range(3)
        ]
        before = [_term([x[i][j] for i in range(3)], nearest) for j in range(taxa)]
        options: list[tuple[Fraction, Transfer | None] | None] = [None] * (budget + 1)
        options[0] = (Fraction(), None)
        for site in range(3):
            effects: list[dict[int, Fraction]] = []
            for taxon in range(taxa):
                changed: dict[int, Fraction] = {}
                for delta in range(-min(budget, counts[site][bi][taxon]), budget + 1):
                    values = [x[i][taxon] for i in range(3)]
                    values[site] += Fraction(delta, totals[site])
                    changed[delta] = _term(values, nearest) - before[taxon]
                effects.append(changed)
            for left, right in permutations(range(taxa), 2):
                for amount in range(1, min(budget, counts[site][bi][left]) + 1):
                    change = effects[left][-amount] + effects[right][amount]
                    previous = options[amount]
                    if previous is None or change > previous[0]:
                        options[amount] = (
                            change,
                            Transfer(bi, site, left, right, amount),
                        )
        following: dict[int, tuple[Fraction, tuple[Transfer, ...]]] = {}
        for prior, (gain, path) in states.items():
            for cost, option in enumerate(options[: budget - prior + 1]):
                if option is None:
                    continue
                value, transfer = option
                candidate = gain + value
                total = prior + cost
                if total not in following or candidate > following[total][0]:
                    following[total] = (
                        candidate,
                        path + (() if transfer is None else (transfer,)),
                    )
        states = following
    scale = 3 * bins * taxa
    for cost in range(budget + 1):
        if cost in states and baseline + states[cost][0] / scale > 0:
            return TransferBound(baseline, cost, states[cost][1], budget)
    return TransferBound(baseline, None, (), budget)


def hellinger_means(
    counts: Sequence[Sequence[Sequence[int]]],
    nearest: Sequence[int],
    taxa: Sequence[str],
) -> tuple[float, float]:
    """Return equal-site/bin stable Hellinger means on the full named support.

    These are binary64 diagnostics for the supplied count snapshot and donor
    roster; the exact MAE optimum does not bound or optimise this score.
    """
    from bijux_pollenomics.analysis.lra_validation.metrics import hellinger_distance

    bins, width = _validate_counts(counts)
    if len(taxa) != width or len(set(taxa)) != width:
        raise ValueError("taxon names must uniquely identify the full panel")
    score_panel(counts, nearest, tuple(range(width)))
    totals = [0.0, 0.0]
    for target in range(3):
        donors = [i for i in range(3) if i != target]
        for bi in range(bins):
            compositions = [
                {
                    name: count / sum(counts[i][bi])
                    for name, count in zip(taxa, counts[i][bi], strict=True)
                }
                for i in range(3)
            ]
            observed = compositions[target]
            chosen = compositions[nearest[target]]
            mean = {
                name: (compositions[donors[0]][name] + compositions[donors[1]][name])
                / 2
                for name in taxa
            }
            totals[0] += hellinger_distance(chosen, observed)
            totals[1] += hellinger_distance(mean, observed)
    return totals[0] / (3 * bins), totals[1] / (3 * bins)
