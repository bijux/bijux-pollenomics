"""Exact finite counting laws, refusals, couplings and conditional coverage."""

from fractions import Fraction as F
from math import comb

import pytest

from bijux_pollenomics_dev.lra_validation.predictive_uncertainty.finite_counting import (
    CountingMixture,
    PollenAtom,
    finite_counting_mixture,
    iid_count_tv_bound,
)

IDENTITY = "a" * 64


def _atom(name: str, mass: F, probabilities: tuple[F, ...] | None) -> PollenAtom:
    return PollenAtom(name, mass, probabilities, IDENTITY)


def _law(atoms: tuple[PollenAtom, ...], effort: int = 4) -> CountingMixture:
    return finite_counting_mixture(
        ("A", "B"), atoms, effort=effort, effort_evidence_sha256=IDENTITY
    )


def test_two_atom_mixture_has_between_atom_variance_and_distinct_cdf() -> None:
    atoms = (
        _atom("a", F(1, 2), (F(1, 5), F(4, 5))),
        _atom("b", F(1, 2), (F(4, 5), F(1, 5))),
    )
    result = _law(atoms)
    assert result.status == "complete" and result.intervals is None
    assert result.mean_fraction == (F(1, 2), F(1, 2))
    assert result.fraction_covariance == (
        (F(13, 100), F(-13, 100)),
        (F(-13, 100), F(13, 100)),
    )
    assert result.marginal_count_cdfs is not None
    assert result.marginal_count_cdfs[0][0] == F(257, 1250)
    plug = _law((_atom("mean", F(1), (F(1, 2), F(1, 2))),))
    assert plug.marginal_count_cdfs is not None and plug.marginal_count_cdfs[0][0] == F(
        1, 16
    )
    assert plug.fraction_covariance != result.fraction_covariance
    assert all(cdf[-1] == 1 for cdf in result.marginal_count_cdfs)


def test_exact_count_enumeration_matches_mixture_moments() -> None:
    """Enumerate every binary count, independently of total covariance."""
    atoms = (
        _atom("first", F(1, 3), (F(1, 4), F(3, 4))),
        _atom("second", F(2, 3), (F(2, 3), F(1, 3))),
    )
    result = _law(atoms, effort=4)
    probabilities = tuple(
        sum(
            atom.mass
            * comb(4, k)
            * atom.probabilities[0] ** k
            * atom.probabilities[1] ** (4 - k)
            for atom in atoms
            if atom.probabilities is not None
        )
        for k in range(5)
    )
    mean = sum((F(k, 4) * probabilities[k] for k in range(5)), F())
    variance = sum(((F(k, 4) - mean) ** 2 * probabilities[k] for k in range(5)), F())
    assert result.mean_fraction == (mean, 1 - mean)
    assert result.fraction_covariance == ((variance, -variance), (-variance, variance))
    assert result.marginal_count_cdfs is not None
    assert result.marginal_count_cdfs[0] == tuple(
        sum(probabilities[: k + 1], F()) for k in range(5)
    )


def test_refused_mass_is_not_renormalized() -> None:
    valid = _atom("valid", F(1), (F(1, 2), F(1, 2)))
    zero = _atom("zero-refusal", F(0), None)
    result = _law((valid, zero))
    assert result.status == "complete" and result.atoms == (valid, zero)
    refused = _law(
        (_atom("valid", F(1, 2), valid.probabilities), _atom("refused", F(1, 2), None))
    )
    assert refused.status == "withheld"
    assert (
        refused.mean_fraction
        is refused.fraction_covariance
        is refused.marginal_count_cdfs
        is refused.intervals
        is None
    )
    with pytest.raises(ValueError, match="mass"):
        _law((_atom("incomplete", F(1, 2), valid.probabilities),))
    with pytest.raises(ValueError, match="unique"):
        _law(
            (
                _atom("same", F(1, 2), valid.probabilities),
                _atom("same", F(1, 2), valid.probabilities),
            )
        )


def test_fixed_coordinate_marginals_do_not_identify_joint_covariance() -> None:
    def vector(u: F, v: F) -> tuple[F, ...]:
        return (u / 2, (1 - u) / 2, v / 2, (1 - v) / 2)

    low, high = F(1, 5), F(4, 5)
    positive = (
        _atom("lo", F(1, 2), vector(low, low)),
        _atom("hi", F(1, 2), vector(high, high)),
    )
    negative = (
        _atom("lo", F(1, 2), vector(low, high)),
        _atom("hi", F(1, 2), vector(high, low)),
    )
    left = finite_counting_mixture(
        ("A", "B", "C", "D"), positive, effort=64, effort_evidence_sha256=IDENTITY
    )
    right = finite_counting_mixture(
        ("A", "B", "C", "D"), negative, effort=64, effort_evidence_sha256=IDENTITY
    )
    assert left.mean_fraction == right.mean_fraction
    assert left.marginal_count_cdfs == right.marginal_count_cdfs
    assert (
        left.fraction_covariance is not None and right.fraction_covariance is not None
    )
    assert left.fraction_covariance[0][2] > 0 > right.fraction_covariance[0][2]


def test_probability_error_coupling_bound() -> None:
    first = (F(1, 5), F(4, 5))
    second = (F(3, 10), F(7, 10))
    for n in (1, 4):
        observed = (
            sum(
                (
                    abs(
                        F(comb(n, k)) * first[0] ** k * first[1] ** (n - k)
                        - F(comb(n, k)) * second[0] ** k * second[1] ** (n - k)
                    )
                    for k in range(n + 1)
                ),
                F(),
            )
            / 2
        )
        bound = iid_count_tv_bound(first, second, effort=n)
        assert observed <= bound
        if n == 1:
            assert observed == bound


def _coverage_and_width(n: int) -> tuple[F, F]:
    forecast = (F(4, 5), F(1, 5))
    result = _law((_atom("biased", F(1), forecast),), effort=n)
    assert result.marginal_count_cdfs is not None
    cdf = result.marginal_count_cdfs[0]
    low = next(k for k, value in enumerate(cdf) if value >= F(1, 40))
    high = next(k for k, value in enumerate(cdf) if value >= F(39, 40))
    coverage = sum((F(comb(n, k), 2**n) for k in range(low, high + 1)), F())
    return coverage, F(high - low, n)


def test_higher_effort_can_reduce_coverage_under_declared_bias() -> None:
    """A hypothetical true half-probability law is not a field coverage claim."""
    low_coverage, low_width = _coverage_and_width(8)
    high_coverage, high_width = _coverage_and_width(64)
    assert high_coverage < low_coverage
    assert high_width < low_width
