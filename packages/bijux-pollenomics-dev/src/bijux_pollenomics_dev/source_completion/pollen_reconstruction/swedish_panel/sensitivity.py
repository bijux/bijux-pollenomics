"""Exact reclosure and within-panel MAE for three held-out pollen sites.

Counts, common bin identities and distinct nearest donors are caller premises.
The values describe represented count profiles, not botanical source truth.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction


class ZeroDenominator(ValueError):
    """A represented site/bin has no counts in the selected panel."""


@dataclass(frozen=True)
class PanelScore:
    """Exact equal-site, equal-bin, equal-taxon error for one panel."""

    nearest: Fraction
    training_mean: Fraction
    retained: tuple[tuple[int, ...], ...]
    retained_fraction: tuple[tuple[Fraction, ...], ...]


@dataclass(frozen=True)
class RetentionCertificate:
    """Exact comparisons on the highest-retention frontier and undefined masks."""

    maximum_retained: int
    winners: tuple[tuple[int, ...], ...]
    undefined_masks: tuple[int, ...]
    frontier: tuple[tuple[int, int, str], ...]


def _mean_losses(
    counts: Sequence[Sequence[Sequence[int]]],
    nearest: Sequence[int],
    panel: Sequence[int],
    denominators: tuple[tuple[int, ...], ...],
) -> tuple[Fraction, Fraction]:
    nearest_loss = Fraction()
    mean_loss = Fraction()
    bins = len(denominators[0])
    for b in range(bins):
        d0, d1, d2 = (site[b] for site in denominators)
        common = d0 * d1 * d2
        weights = (d1 * d2, d0 * d2, d0 * d1)
        nearest_numerator = 0
        mean_numerator = 0
        for taxon in panel:
            scaled = tuple(counts[i][b][taxon] * weights[i] for i in range(3))
            joint = sum(scaled)
            for i, observed in enumerate(scaled):
                nearest_numerator += abs(observed - scaled[nearest[i]])
                mean_numerator += abs(3 * observed - joint)
        nearest_loss += Fraction(nearest_numerator, common)
        mean_loss += Fraction(mean_numerator, 2 * common)
    scale = 3 * bins * len(panel)
    return nearest_loss / scale, mean_loss / scale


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
    nearest_loss, mean_loss = _mean_losses(counts, nearest, panel, retained)
    fractions = tuple(
        tuple(
            Fraction(kept, sum(row)) for kept, row in zip(site_kept, site, strict=True)
        )
        for site_kept, site in zip(retained, counts, strict=True)
    )
    return PanelScore(nearest_loss, mean_loss, retained, fractions)


def score_without_reclosure(
    counts: Sequence[Sequence[Sequence[int]]],
    nearest: Sequence[int],
    panel: Sequence[int],
) -> tuple[Fraction, Fraction]:
    """Measure the different loss obtained by masking full-panel residuals."""
    score_panel(counts, nearest, panel)
    full = tuple(tuple(sum(row) for row in site) for site in counts)
    return _mean_losses(counts, nearest, panel, full)


def maximal_retention_reversals(
    counts: Sequence[Sequence[Sequence[int]]], nearest: Sequence[int]
) -> tuple[int, tuple[tuple[int, ...], ...]]:
    """Return every tied maximum-retention strict reversal on the finite panel."""
    result = certify_retention(counts, nearest)
    return result.maximum_retained, result.winners


def certify_retention(
    counts: Sequence[Sequence[Sequence[int]]], nearest: Sequence[int]
) -> RetentionCertificate:
    """Classify every undefined mask and record all exact frontier verdicts."""
    if not counts or not counts[0] or not counts[0][0]:
        raise ValueError("nonempty counts are required")
    taxa = len(counts[0][0])
    if taxa > 16:
        raise ValueError("at most 16 taxa are supported for exhaustive search")
    baseline = score_panel(counts, nearest, list(range(taxa)))
    if baseline.nearest >= baseline.training_mean:
        raise ValueError("full panel does not have a strict nearest-site advantage")
    totals = [sum(row[i] for site in counts for row in site) for i in range(taxa)]
    full = (1 << taxa) - 1
    support = {
        sum(1 << i for i, value in enumerate(row) if value > 0)
        for site in counts
        for row in site
    }
    undefined = tuple(
        mask for mask in range(1, full + 1) if any(mask & row == 0 for row in support)
    )
    refused = set(undefined)
    population = sorted(
        (
            (sum(totals[i] for i in range(taxa) if mask & (1 << i)), mask)
            for mask in range(1, full + 1)
        ),
        key=lambda item: (-item[0], full ^ item[1]),
    )
    best: int | None = None
    winners: list[tuple[int, ...]] = []
    frontier = []
    for retained, mask in population:
        if best is not None and retained < best:
            break
        if mask in refused:
            frontier.append((mask, retained, "undefined"))
            continue
        panel = tuple(i for i in range(taxa) if mask & (1 << i))
        score = score_panel(counts, nearest, panel)
        if score.nearest > score.training_mean:
            best = retained
            winners.append(panel)
            verdict = "training_mean"
        elif score.nearest < score.training_mean:
            verdict = "nearest_site"
        else:
            verdict = "tie"
        frontier.append((mask, retained, verdict))
    if best is None:
        raise ValueError("no strict reversal exists in the represented panel universe")
    return RetentionCertificate(best, tuple(winners), undefined, tuple(frontier))
