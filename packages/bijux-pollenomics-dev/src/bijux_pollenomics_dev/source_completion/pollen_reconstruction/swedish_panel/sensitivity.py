"""Exact reclosure and within-panel MAE for three held-out pollen sites.

Counts, common bin identities and distinct nearest donors are caller premises.
The values describe represented count profiles, not botanical source truth.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import product


class ZeroDenominator(ValueError):
    """A represented site/bin has no counts in the selected panel."""


@dataclass(frozen=True)
class PanelScore:
    """Exact equal-site, equal-bin, equal-taxon error for one panel."""

    nearest: Fraction
    training_mean: Fraction
    retained: tuple[tuple[int, ...], ...]
    retained_fraction: tuple[tuple[Fraction, ...], ...]


def score_panel(
    counts: Sequence[Sequence[Sequence[int]]],
    nearest: Sequence[int],
    panel: Sequence[int],
) -> PanelScore:
    """Reclose target and both donor counts before comparing two baselines.

    Each of three sites must supply the same positive number of bins and taxa.
    A zero selected denominator refuses the entire panel. Donors and bins are
    assumed correctly identified by the caller; no spatial inference is made.
    """
    if len(counts) != 3 or len(nearest) != 3:
        raise ValueError("three sites and three nearest donors are required")
    bins = len(counts[0])
    if bins == 0 or any(len(site) != bins for site in counts):
        raise ValueError("common nonempty bins are required")
    taxa = len(counts[0][0])
    if not taxa or any(
        len(row) != taxa or any(type(x) is not int or x < 0 for x in row)
        for site in counts
        for row in site
    ):
        raise ValueError("count axes must match and contain nonnegative integers")
    if (
        not panel
        or len(set(panel)) != len(panel)
        or any(type(i) is not int or not 0 <= i < taxa for i in panel)
    ):
        raise ValueError("panel indices must be nonempty, unique and in range")
    if any(
        type(donor) is not int or donor not in range(3) or donor == target
        for target, donor in enumerate(nearest)
    ):
        raise ValueError("each target needs a distinct nearest donor")
    retained = tuple(
        tuple(sum(row[i] for i in panel) for row in site) for site in counts
    )
    if any(value == 0 for site in retained for value in site):
        raise ZeroDenominator("selected panel has a zero denominator")
    losses = [Fraction(), Fraction()]
    for target, bin_index in product(range(3), range(bins)):
        donors = [i for i in range(3) if i != target]
        for taxon in panel:
            observed = Fraction(
                counts[target][bin_index][taxon], retained[target][bin_index]
            )
            a, b = (
                Fraction(counts[i][bin_index][taxon], retained[i][bin_index])
                for i in donors
            )
            chosen = a if donors[0] == nearest[target] else b
            losses[0] += abs(observed - chosen)
            losses[1] += abs(observed - (a + b) / 2)
    denominator = 3 * bins * len(panel)
    fractions = tuple(
        tuple(Fraction(retained[s][b], sum(counts[s][b])) for b in range(bins))
        for s in range(3)
    )
    return PanelScore(
        losses[0] / denominator, losses[1] / denominator, retained, fractions
    )


def maximal_retention_reversals(
    counts: Sequence[Sequence[Sequence[int]]], nearest: Sequence[int]
) -> tuple[int, tuple[tuple[int, ...], ...]]:
    """Exhaustively return all minimum-removed strict MAE reversals.

    Enumeration orders panels by removed represented grains and stops only
    after every panel with the winning removal count has been tested. This
    proves the retention bound over this finite panel universe, conditional on
    the supplied counts and donor identities; zero-denominator panels refuse.
    This implementation is intended for a small, trusted taxon roster.
    """
    if not counts or not counts[0] or not counts[0][0]:
        raise ValueError("nonempty counts are required")
    taxa = len(counts[0][0])
    if taxa > 16:
        raise ValueError("at most 16 taxa are supported for exhaustive search")
    baseline = score_panel(counts, nearest, list(range(taxa)))
    if baseline.nearest >= baseline.training_mean:
        raise ValueError("full panel does not have a strict nearest-site advantage")
    totals = [sum(row[i] for site in counts for row in site) for i in range(taxa)]
    removals = [
        (sum(totals[i] for i in range(taxa) if mask & (1 << i)), mask)
        for mask in range(1 << taxa)
        if mask != (1 << taxa) - 1
    ]
    removals.sort()
    best: int | None = None
    winners: list[tuple[int, ...]] = []
    for removed, mask in removals:
        if best is not None and removed > best:
            break
        panel = tuple(i for i in range(taxa) if not mask & (1 << i))
        try:
            score = score_panel(counts, nearest, panel)
        except ZeroDenominator:
            continue
        if score.nearest > score.training_mean:
            best = removed
            winners.append(panel)
    if best is None:
        raise ValueError("no strict reversal exists in the represented panel universe")
    return sum(totals) - best, tuple(winners)
