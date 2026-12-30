"""Exact common-cover diagnostics on the maintained BOKE and BUS cohort."""

from dataclasses import dataclass
from fractions import Fraction
from math import comb
from pathlib import Path
from typing import Any

from . import cohort, conditional_adequacy, producer

Interval = tuple[Fraction, Fraction]
Pair = tuple[int, int]
Responses = tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]


@dataclass(frozen=True, slots=True)
class RootComparison:
    """Separate the represented-model root from the floating-point fit."""

    root: Interval
    fitted_cover: Fraction
    fitted_error_upper: Fraction
    corrected_pool_cover: Fraction
    pool_minus_root: Interval


def root_comparison(
    counts: tuple[Pair, Pair], responses: Responses, candidate: Fraction
) -> RootComparison:
    """Bracket the common cover by exact signs of its log-odds score.

    For site s, p_s(v) = a_sB v / (a_sB v + a_sU (1-v)).
    The score with respect to log(v/(1-v)) is B - sum_s N_s p_s(v).
    Positive response ratios make each p_s strictly increasing. Positive
    aggregate counts of both taxa give opposite signs at 0 and 1, so the
    score has one zero and the likelihood has one interior maximum.
    """
    if any(type(n) is not int or n < 0 for row in counts for n in row):
        raise ValueError("Common-cover counts must be nonnegative integers")
    if any(n <= 0 for n in map(sum, counts)) or any(
        n <= 0 for n in map(sum, zip(*counts, strict=True))
    ):
        raise ValueError("Common-cover root requires both sites and both taxa")
    if any(a <= 0 for response in responses for a in response):
        raise ValueError("Common-cover responses must be positive")
    if not 0 <= candidate <= 1:
        raise ValueError("Fitted cover is outside its represented domain")

    def score(cover: Fraction) -> Fraction:
        value = Fraction()
        for (betula, ulmus), (a, b) in zip(counts, responses, strict=True):
            expected = (betula + ulmus) * a * cover / (a * cover + b * (1 - cover))
            value += betula - expected
        return value

    lo, hi = Fraction(0), Fraction(1)
    for _ in range(60):
        midpoint = (lo + hi) / 2
        result = score(midpoint)
        if result == 0:
            lo = hi = midpoint
            break
        if result > 0:
            lo = midpoint
        else:
            hi = midpoint
    if score(lo) < 0 or score(hi) > 0:
        raise ValueError("Common-cover root enclosure has invalid signs")

    left = sum(
        (Fraction(n[0]) / a[0] for n, a in zip(counts, responses, strict=True)),
        Fraction(),
    )
    right = sum(
        (Fraction(n[1]) / a[1] for n, a in zip(counts, responses, strict=True)),
        Fraction(),
    )
    pooled = left / (left + right)
    return RootComparison(
        (lo, hi),
        candidate,
        max(abs(candidate - lo), abs(candidate - hi)),
        pooled,
        (pooled - hi, pooled - lo),
    )


def _inclusive_tails(counts: tuple[Pair, Pair], odds: Fraction) -> Interval:
    """Sum the finite fixed-margin law independently of the maintained recurrence."""
    first, second = counts
    n1, n2 = sum(first), sum(second)
    betula = first[0] + second[0]
    lo, hi = max(0, betula - n2), min(n1, betula)
    left = right = total = 0
    for k in range(lo, hi + 1):
        weight = (
            comb(n1, k)
            * comb(n2, betula - k)
            * odds.numerator ** (k - lo)
            * odds.denominator ** (hi - k)
        )
        left += weight if k <= first[0] else 0
        right += weight if k >= first[0] else 0
        total += weight
    return Fraction(left, total), Fraction(right, total)


def verify_cover_odds_bracket(
    counts: tuple[Pair, Pair],
    response_odds: Fraction,
    lower: Interval,
    upper: Interval,
    *,
    alpha: Fraction = Fraction(1, 20),
) -> tuple[Interval, Interval]:
    """Check finite endpoint brackets for a marginal equal-tail inversion.

    The combined odds are response odds times cover odds ratio. For two
    positive odds values, the ratio of their count masses is proportional
    to a strictly increasing function of k. Cross-multiplying the weights
    on either side of any interior cut proves monotone inclusive tails.
    For the lower limit the increasing upper tail must cross alpha/2;
    for the upper limit the decreasing lower tail must cross alpha/2.
    A limit attained only at zero or infinity has no finite crossing.
    """
    if (
        response_odds <= 0
        or not 0 < alpha < 1
        or not 0 < lower[0] < lower[1] <= upper[0] < upper[1]
    ):
        raise ValueError("Expected positive response odds and ordered finite brackets")
    lower_tails = [_inclusive_tails(counts, response_odds * x)[1] for x in lower]
    upper_tails = [_inclusive_tails(counts, response_odds * x)[0] for x in upper]
    target = alpha / 2
    if (
        not lower_tails[0] <= target <= lower_tails[1]
        or not upper_tails[1] <= target <= upper_tails[0]
    ):
        raise ValueError("Tail inequalities do not certify both finite endpoints")
    return lower, upper


def two_owner_bootstrap(
    counts: tuple[Pair, Pair], responses: Responses, draws: int
) -> Fraction:
    """Expected closed Betula cover for uniform ordered draws with replacement.

    The class with k copies of the first site contains choose(draws, k)
    words, each with probability 2**(-draws). Responses and owner identities
    are held fixed, and each draw closes its own corrected mass.
    """
    if type(draws) is not int or not 1 <= draws <= 64:
        raise ValueError("Expected a bounded positive integer draw length")
    if any(type(n) is not int or n < 0 for row in counts for n in row):
        raise ValueError("Bootstrap counts must be nonnegative integers")
    if any(sum(row) <= 0 for row in counts) or any(
        a <= 0 for row in responses for a in row
    ):
        raise ValueError(
            "Bootstrap requires positive effort and response support per site"
        )
    (left_a, left_b), (right_a, right_b) = (
        tuple(Fraction(n) / a for n, a in zip(row, response, strict=True))
        for row, response in zip(counts, responses, strict=True)
    )
    expectation = Fraction()
    for k in range(draws + 1):
        a = k * left_a + (draws - k) * right_a
        b = k * left_b + (draws - k) * right_b
        expectation += comb(draws, k) * a / (a + b)
    return expectation / (1 << draws)


def replay(repository: Path) -> dict[str, Any]:
    """Use the current admitted source roster and original maintained estimators."""
    loaded = cohort.load_groups(repository)
    first_response, second_response = (
        site["response_PPE_times_K"] for site in loaded["cores"]
    )
    a_betula, a_ulmus = map(Fraction.from_float, first_response)
    b_betula, b_ulmus = map(Fraction.from_float, second_response)
    responses = ((a_betula, a_ulmus), (b_betula, b_ulmus))
    original = producer.evaluate(loaded)
    result = []
    for group in original:
        if group["status"] != "computed":
            raise ValueError("Expected a computed common-cover source window")
        a, b = (tuple(site["projected_counts"]) for site in group["sites"])
        counts = (a, b)
        comparison = root_comparison(
            counts, responses, Fraction(group["common_cover_fit"]["cover"][0])
        )
        conditional = conditional_adequacy.conditional_test(
            counts,
            [site["response_PPE_times_K"] for site in loaded["cores"]],
            taxon_measured=[site["taxon_measured"] for site in group["sites"]],
        )
        if conditional.status != "computed":
            raise ValueError("Expected an informative matched window")
        # Increasing odds multiplies relative mass at k by an increasing
        # function of k. Therefore lower inclusive tails decrease and upper
        # inclusive tails increase. Each named worst case is an attained endpoint.
        left, _ = _inclusive_tails(counts, Fraction(9, 10))
        _, right = _inclusive_tails(counts, Fraction(11, 10))
        result.append(
            {
                "window": tuple(group["window_cal_bp"]),
                "sample_ids": [site["sample_ids"] for site in group["sites"]],
                "counts": counts,
                "comparison": comparison,
                "maintained_pool": group["geometry_correct_then_pool"]["cover"][0],
                "odds": conditional.odds,
                "p_value": conditional.p_value,
                "uniform_rejection_tail": min(left, right) * 2,
                "bootstrap_shifts": tuple(
                    two_owner_bootstrap(counts, responses, n)
                    - comparison.corrected_pool_cover
                    for n in range(1, 9)
                ),
            }
        )
    threshold = Fraction(1, 20)
    ordered = sorted(result, key=lambda row: (row["p_value"], row["window"]))
    holm = []
    for remaining, row in zip(range(len(ordered), 0, -1), ordered, strict=True):
        if row["p_value"] > threshold / remaining:
            break
        holm.append(row["window"])
    return {
        "rows": result,
        "cores": loaded["cores"],
        "scientific_inputs": loaded["scientific_inputs"],
        "unmatched": loaded["unmatched"],
        "bonferroni_rejects": [
            row["window"] for row in result if row["p_value"] <= threshold / len(result)
        ],
        "uniform_response_rejects": [
            row["window"]
            for row in result
            if row["uniform_rejection_tail"] <= threshold / len(result)
        ],
        "holm_rejects": holm,
    }
