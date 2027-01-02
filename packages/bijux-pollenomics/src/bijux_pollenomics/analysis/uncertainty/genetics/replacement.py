"""Exact binary-genotype selection and cluster-testing controls."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import comb

Q = Fraction


@dataclass(frozen=True)
class SamplingModel:
    """Population frequency and declared genotype-dependent observation law."""

    name: str
    allele_frequency: Q
    select_zero: Q
    select_one: Q
    missing: Q
    sample_time: int


def observation_law(model: SamplingModel) -> tuple[Q, Q, Q]:
    """Return (missing, zero, one) after declared selection and missingness."""
    if (
        not isinstance(model, SamplingModel)
        or not isinstance(model.name, str)
        or not model.name.strip()
        or any(
            type(v) is not Q
            for v in (
                model.allele_frequency,
                model.select_zero,
                model.select_one,
                model.missing,
            )
        )
        or not all(
            0 <= v <= 1
            for v in (
                model.allele_frequency,
                model.select_zero,
                model.select_one,
                model.missing,
            )
        )
        or type(model.sample_time) is not int
        or model.sample_time < 0
    ):
        raise ValueError(
            "identified exact unit probabilities and a nonnegative sample time required"
        )
    p, a0, a1, missing = (
        model.allele_frequency,
        model.select_zero,
        model.select_one,
        model.missing,
    )
    if (6 * p).denominator != 1:
        raise ValueError("frequency must be attainable in the six-copy population")
    denominator = (1 - p) * a0 + p * a1
    if denominator == 0:
        raise ValueError("selection has zero support")
    selected_one = p * a1 / denominator
    return missing, (1 - missing) * (1 - selected_one), (1 - missing) * selected_one


def minimum_separation(
    continuity: tuple[SamplingModel, ...],
    replacement: tuple[SamplingModel, ...],
    *,
    require_equal_time: bool = False,
) -> tuple[Q, Q, str, str]:
    """Return minimum total variation, two-point testing lower bound and witnesses."""
    if (
        not isinstance(continuity, tuple)
        or not isinstance(replacement, tuple)
        or not continuity
        or not replacement
    ):
        raise ValueError("both hypothesis families must be nonempty")
    if type(require_equal_time) is not bool:
        raise ValueError("the sample-time comparison must be explicit")
    for family in (continuity, replacement):
        for model in family:
            observation_law(model)
        if len({model.name for model in family}) != len(family):
            raise ValueError("model identities must be unique within each family")
    candidates = []
    for c in continuity:
        left = observation_law(c)
        for r in replacement:
            if require_equal_time and c.sample_time != r.sample_time:
                continue
            right = observation_law(r)
            tv = sum((abs(a - b) for a, b in zip(left, right, strict=True)), Q()) / 2
            candidates.append((tv, c.name, r.name))
    if not candidates:
        raise ValueError("no comparable sample-time support")
    tv, c_name, r_name = min(candidates)
    return tv, (1 - tv) / 2, c_name, r_name


def genotype_cluster_law(
    p: Q, n: int, *, independent_contexts: bool
) -> dict[tuple[int, ...], Q]:
    """Enumerate repeated related-genotype or independent-context observations."""
    if type(p) is not Q or not 0 <= p <= 1 or type(n) is not int or not 1 <= n <= 12:
        raise ValueError("exact probability and one to twelve observations required")
    if (6 * p).denominator != 1:
        raise ValueError("frequency must be attainable in the six-copy population")
    if type(independent_contexts) is not bool:
        raise ValueError("cluster sampling law must be explicit")
    if not independent_contexts:
        return {(0,) * n: 1 - p, (1,) * n: p}
    return {
        values: p ** sum(values) * (1 - p) ** (n - sum(values))
        for values in product((0, 1), repeat=n)
    }


def equal_prior_error(
    left: dict[tuple[int, ...], Q], right: dict[tuple[int, ...], Q]
) -> Q:
    """Return exact minimum average error for two finite simple laws."""
    for law in (left, right):
        if (
            not law
            or any(type(v) is not Q or v < 0 for v in law.values())
            or sum(law.values(), Q()) != 1
        ):
            raise ValueError("a normalized exact finite law is required")
    keys = left.keys() | right.keys()
    return sum((min(left.get(k, Q()), right.get(k, Q())) for k in keys), Q()) / 2


def drift_transition(old_ones: int, new_ones: int) -> Q:
    """Six-copy Wright–Fisher transition probability for a neutral marker."""
    if (
        type(old_ones) is not int
        or type(new_ones) is not int
        or not 0 <= old_ones <= 6
        or not 0 <= new_ones <= 6
    ):
        raise ValueError("six-copy allele counts must be integers from zero to six")
    p = Q(old_ones, 6)
    return comb(6, new_ones) * p**new_ones * (1 - p) ** (6 - new_ones)
