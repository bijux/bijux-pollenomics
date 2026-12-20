"""Check Maher score branches, boundaries and the represented REVEALS consumer."""

from copy import deepcopy
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import product
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction import draws
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


class FixedNormal:
    """Supply declared normal scores to exercise exact represented branches."""

    def __init__(self, scores: list[float]) -> None:
        self.scores = scores
        self.calls = 0

    def normal(self, *, size: int) -> np.ndarray[Any, Any]:
        assert size == len(self.scores)
        self.calls += 1
        return np.asarray(self.scores)


def _decimal_score(p: float, total: float, score: float) -> float:
    """Evaluate the exact real score of the represented binary64 inputs."""
    with localcontext() as context:
        context.prec = 200
        fraction, n, z = map(Decimal.from_float, (p, total, score))
        offset = fraction + z * z / (2 * n)
        root = (fraction * (1 - fraction) / n + z * z / (4 * n * n)).sqrt()
        result = (offset + z * root) / (1 + z * z / n)
        return float(100 * result)


def test_rational_score_equation_and_signed_branches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both roots satisfy the same score equation with their declared signs."""
    monkeypatch.setattr(draws, "rng_from", lambda _rng: FixedNormal([-1, -1]))
    result = draws.maher_counts(pollen=[1, 3])
    np.testing.assert_allclose(result, [10.0, 50.0], rtol=0, atol=1e-14)
    for p, q in ((Fraction(1, 4), Fraction(1, 10)), (Fraction(3, 4), Fraction(1, 2))):
        assert 4 * (q - p) ** 2 == q * (1 - q)
        assert q < p
    monkeypatch.setattr(draws, "rng_from", lambda _rng: FixedNormal([1, 1]))
    result = draws.maher_counts(pollen=[1, 3])
    np.testing.assert_allclose(result, [50.0, 90.0], rtol=0, atol=1e-14)
    assert 4 * (Fraction(1, 2) - Fraction(1, 4)) ** 2 == Fraction(1, 2) ** 2
    symmetric_mean = (Fraction(1, 10) + Fraction(1, 2)) / 2
    assert symmetric_mean == Fraction(1, 2) + (Fraction(1, 4) - Fraction(1, 2)) / (
        1 + Fraction(1, 4)
    )


def test_boundary_atoms_and_binomial_coverage_control(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Boundary half-branches need a separate count-law coverage calculation."""
    monkeypatch.setattr(draws, "rng_from", lambda _rng: FixedNormal([-2, 2]))
    np.testing.assert_array_equal(draws.maher_counts(pollen=[0, 1]), [0, 100])
    monkeypatch.setattr(draws, "rng_from", lambda _rng: FixedNormal([2, -2]))
    np.testing.assert_array_equal(draws.maher_counts(pollen=[0, 1]), [80, 20])
    intervals = ((Fraction(0), Fraction(4, 5)), (Fraction(1, 5), Fraction(1)))
    truth = Fraction(1, 10)
    coverage = sum(
        probability
        for (lo, hi), probability in zip(intervals, (1 - truth, truth), strict=True)
        if lo <= truth <= hi
    )
    assert coverage == Fraction(9, 10)


def test_deep_tails_and_large_total_match_decimal_score(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise ordinary cancellation and large-total signed score branches."""
    monkeypatch.setattr(draws, "rng_from", lambda _rng: FixedNormal([-10_000, 10_000]))
    actual = draws.maher_counts(pollen=[1, 3])
    expected = [
        _decimal_score(0.25, 4.0, -10_000.0),
        _decimal_score(0.75, 4.0, 10_000.0),
    ]
    np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=0)
    monkeypatch.setattr(draws, "rng_from", lambda _rng: FixedNormal([-1, 1]))
    counts = np.array([1.0, 1e200])
    total = float(counts.sum())
    represented_p = counts / total
    actual = draws.maher_counts(pollen=counts)
    expected = [
        _decimal_score(float(represented_p[0]), total, -1.0),
        _decimal_score(float(represented_p[1]), total, 1.0),
    ]
    assert actual[0] > 0
    np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=0)


def test_ideal_mean_shift_and_actual_reveals_closure() -> None:
    """Normal-score symmetry shifts means and later normalization couples outputs."""
    width = 18.0 / 60_000
    z = (np.arange(60_000) + 0.5) * width - 9.0
    density = np.exp(-(z**2) / 2) / np.sqrt(2 * np.pi)
    multiplier = float(np.sum(density / (1 + z**2 / 4)) * width)
    p = 0.25
    mean = 0.5 + (p - 0.5) * multiplier
    assert p < mean < 0.5
    direct = (p + z**2 / 8 + z * np.sqrt(p * (1 - p) / 4 + z**2 / 64)) / (1 + z**2 / 4)
    assert float(np.sum(direct * density) * width) == pytest.approx(
        mean, rel=0, abs=1e-12
    )
    sample = draws.maher_counts(pollen=[1, 3], rng=0)
    assert not np.isclose(sample.sum(), 100.0, rtol=0, atol=1e-8)
    closed = reveals_cover(sample, [1, 1], [1, 1], round_digits=None)
    np.testing.assert_allclose(closed, 100 * sample / sample.sum(), rtol=0, atol=1e-12)
    assert closed.sum() == pytest.approx(100, rel=0, abs=1e-12)
    first = [
        a / (a + b)
        for a, b in product(
            (Fraction(1, 10), Fraction(1, 2)), (Fraction(1, 2), Fraction(9, 10))
        )
    ]
    first_mean = sum(first, Fraction()) / len(first)
    variance = sum(((value - first_mean) ** 2 for value in first), Fraction()) / len(
        first
    )
    assert variance > 0
    assert (
        sum(
            (
                (value - first_mean) * ((1 - value) - (1 - first_mean))
                for value in first
            ),
            Fraction(),
        )
        / len(first)
        == -variance
    )


def test_large_and_unresolved_totals_and_legacy_metadata() -> None:
    """Preserve finite large-total behavior and explicit entry-point boundaries."""
    large = draws.maher_counts(pollen=[1e200, 1e200], rng=1)
    assert np.isfinite(large).all()
    np.testing.assert_allclose(large, [50, 50], rtol=0, atol=1e-12)
    rng = np.random.default_rng(2)
    before = deepcopy(rng.bit_generator.state)
    with pytest.raises(ValidationError, match="too small"):
        draws.maher_counts(pollen=[1e-160, 1e-160], rng=rng)
    assert rng.bit_generator.state == before
    with pytest.raises(ValidationError, match="positive"):
        draws.maher_counts(pollen=[0, 0], rng=rng)
    assert rng.bit_generator.state == before
    with pytest.raises(ValidationError, match="finite"):
        draws.maher_counts(pollen=[np.finfo(float).max, np.finfo(float).max], rng=rng)
    assert rng.bit_generator.state == before
    np.testing.assert_array_equal(
        draws.rMaher(pollen=[999, 1, 3], rng=0),
        draws.maher_counts(pollen=[1, 3], rng=0),
    )
    np.testing.assert_array_equal(
        draws.maher_counts(n=1, pollen=[1, 3], rng=0),
        draws.maher_counts(n=7, pollen=[1, 3], rng=0),
    )


def test_unresolved_score_refuses_after_sampling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A nonfinite synthetic score is refused only after the normal call."""
    generator = FixedNormal([float("inf"), 0.0])
    monkeypatch.setattr(draws, "rng_from", lambda _rng: generator)
    with pytest.raises(ValidationError, match="numerically unresolved"):
        draws.maher_counts(pollen=[1, 3])
    assert generator.calls == 1
