"""Conditional comparisons of one site-odds effect across matched windows."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import comb
from pathlib import Path

from . import cohort, simulation_diagnostics
from .sensitivity import Pair

Window = tuple[float, float]
Counts = tuple[Pair, Pair]


@dataclass(frozen=True, slots=True)
class SharedOddsTest:
    """Exact pairwise test with inclusive tails and explicit singleton support."""

    support: Pair
    observed_first: int
    lower_tail: Fraction
    upper_tail: Fraction

    @property
    def p_value(self) -> Fraction:
        """Conservative two-sided probability on the declared conditional law."""
        return min(Fraction(1), 2 * min(self.lower_tail, self.upper_tail))


def _margins(counts: Counts) -> tuple[int, int, int, int]:
    if any(type(x) is not int or x < 0 for row in counts for x in row):
        raise ValueError("Shared-odds tests require measured integer counts")
    (a, b), (c, d) = counts
    return a + b, c + d, a + c, a


def compare_windows(first: Counts, second: Counts) -> SharedOddsTest:
    """Condition out an unknown, common site-odds ratio across two windows.

    Each window conditions first on its two site totals and pooled Betula
    count. Its allocation k has mass proportional to H(k) * odds**k, where
    H(k) is the product of two binomial coefficients. Conditioning next on
    the sum of the two allocations removes the common factor odds**sum.
    This model requires independent window tables and one positive shared
    odds effect under the null. A singleton support gives p=1.
    """
    n, m, b, x = _margins(first)
    r, s, c, y = _margins(second)
    combined = x + y
    lo = max(0, b - m, combined - min(r, c))
    hi = min(n, b, combined - max(0, c - s))
    lower = upper = total = 0
    for i in range(lo, hi + 1):
        j = combined - i
        weight = comb(n, i) * comb(m, b - i) * comb(r, j) * comb(s, c - j)
        total += weight
        if i <= x:
            lower += weight
        if i >= x:
            upper += weight
    if not lo <= x <= hi or total == 0:
        raise ValueError("Observed counts are outside the joint conditional support")
    return SharedOddsTest((lo, hi), x, Fraction(lower, total), Fraction(upper, total))


@dataclass(frozen=True, slots=True)
class PairwiseComparison:
    """Ordered windows, measured sample identities and their exact comparison."""

    first: Window
    second: Window
    sample_ids: tuple[tuple[int, ...], ...]
    result: SharedOddsTest
    rejected: bool


@dataclass(frozen=True, slots=True)
class SharedOddsReplay:
    """One prespecified source roster and a retrospective pairwise family."""

    cores: tuple[str, ...]
    pairs: tuple[PairwiseComparison, ...]
    threshold: Fraction
    within_site_unflagged_rejections: tuple[tuple[Window, Window], ...]


def replay(repository: Path) -> SharedOddsReplay:
    """Bind the exact test family to the same admitted two-taxon site/windows."""
    source = cohort.load_groups(repository)
    if tuple(row["core"] for row in source["cores"]) != cohort.CORES:
        raise ValueError("Ordered site identity differs")
    diagnostics = simulation_diagnostics.replay(repository)
    within_unflagged = {
        key
        for key, boke, bus, _ in diagnostics["paired"]
        if boke != "reject" and bus != "reject"
    }
    rows = source["groups"]
    keys = [tuple(row["window_cal_bp"]) for row in rows]
    if len(keys) != 13 or keys != sorted(set(keys)):
        raise ValueError("Original matched window roster differs")
    threshold = Fraction(1, 20 * comb(len(rows), 2))
    pairs = []
    formerly_unflagged = []
    for before, after in combinations(rows, 2):
        first, second = tuple(before["window_cal_bp"]), tuple(after["window_cal_bp"])
        all_sites = before["sites"] + after["sites"]
        if tuple(site["core"] for site in all_sites) != cohort.CORES * 2 or any(
            site["taxon_measured"] != [True, True] for site in all_sites
        ):
            raise ValueError("Pair changed its ordered measured site axis")
        x1, x2, y1, y2 = (tuple(site["projected_counts"]) for site in all_sites)
        comparison = compare_windows((x1, x2), (y1, y2))
        ids = tuple(tuple(site["sample_ids"]) for site in all_sites)
        if sum(map(len, ids)) != len({sample for owner in ids for sample in owner}):
            raise ValueError("Sample identity reused across the two windows")
        rejected = comparison.p_value <= threshold
        pairs.append(PairwiseComparison(first, second, ids, comparison, rejected))
        if rejected and first in within_unflagged and second in within_unflagged:
            formerly_unflagged.append((first, second))
    return SharedOddsReplay(
        cohort.CORES, tuple(pairs), threshold, tuple(formerly_unflagged)
    )
