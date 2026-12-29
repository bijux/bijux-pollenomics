"""Check the represented whole-vector PPE rejection consumer and law controls."""

from copy import deepcopy
from fractions import Fraction
from math import asin, pi, sqrt

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.analytical import lov
from bijux_pollenomics_lra.reconstruction.draws import rnorm_reveals
from bijux_pollenomics_lra.resources.examples import load_love_example


def test_source_example_uses_first_accepted_whole_vector() -> None:
    """Compare actual example inputs and generator state to full proposal draws."""
    _, _, examples, _ = load_love_example()
    ppe = examples["ppes"]
    means = ppe["ppe"].to_numpy(dtype=float)
    errors = ppe["ppe.error"].to_numpy(dtype=float)
    expected_rng = np.random.default_rng(240)
    proposals = []
    for _ in range(100):
        proposal = expected_rng.normal(means, errors)
        proposals.append(proposal)
        if np.all(proposal >= 0):
            break
    else:
        pytest.fail("Source example did not yield a proposal within the test budget")
    actual_rng = np.random.default_rng(240)
    actual = rnorm_reveals(len(means), means, errors, rng=actual_rng, max_attempts=100)
    np.testing.assert_array_equal(actual, proposals[-1])
    assert actual_rng.bit_generator.state == expected_rng.bit_generator.state
    assert ppe["Taxon"].is_unique


def test_whole_vector_retry_and_exhausted_budget() -> None:
    """A rejected coordinate causes the entire proposal vector to be redrawn."""
    reference = np.random.default_rng(0)
    first = reference.normal(np.zeros(2), np.ones(2))
    second = reference.normal(np.zeros(2), np.ones(2))
    assert np.any(first < 0) and np.all(second >= 0)
    generator = np.random.default_rng(0)
    before = deepcopy(generator.bit_generator.state)
    with pytest.raises(ValidationError, match="exceeded max_attempts"):
        rnorm_reveals(2, [0, 0], [1, 1], rng=generator, max_attempts=1)
    assert generator.bit_generator.state != before
    actual = rnorm_reveals(2, [0, 0], [1, 1], rng=0, max_attempts=2)
    np.testing.assert_array_equal(actual, second)
    assert Fraction(1, 4) == Fraction(1, 2) * Fraction(1, 2)
    assert (1 - Fraction(1, 4)) ** 2 == Fraction(9, 16)


def test_correlated_orthant_is_not_product_of_marginals() -> None:
    """A deterministic angular control illustrates the separate correlated law."""
    rho = 0.5
    q_correlated = 0.25 + asin(rho) / (2 * pi)
    assert q_correlated == pytest.approx(1 / 3, abs=1e-15, rel=0)
    assert q_correlated != pytest.approx(0.25, abs=1e-3, rel=0)
    angle = (np.arange(12000) + 0.5) * (2 * pi / 12000)
    x = np.cos(angle)
    y = rho * x + sqrt(1 - rho**2) * np.sin(angle)
    observed = float(np.mean((x >= 0) & (y >= 0)))
    assert observed == pytest.approx(q_correlated, abs=1 / len(angle), rel=0)


def test_accepted_zero_mean_normal_moments() -> None:
    """Independent midpoint quadrature checks the half-normal moment formulas."""
    width = 10.0 / 50_000
    z = (np.arange(50_000) + 0.5) * width
    density = np.exp(-0.5 * z**2) / sqrt(2 * pi)
    mass = float(np.sum(density) * width)
    mean = float(np.sum(z * density) * width / mass)
    second = float(np.sum(z**2 * density) * width / mass)
    assert mass == pytest.approx(0.5, abs=1e-8, rel=0)
    assert mean == pytest.approx(sqrt(2 / pi), abs=1e-8, rel=0)
    assert second - mean**2 == pytest.approx(1 - 2 / pi, abs=1e-8, rel=0)


def test_represented_zero_is_accepted_but_love_refuses_it() -> None:
    """A zero from positive-scale arithmetic is not positive PPE evidence."""
    tiny = float(np.nextafter(0.0, 1.0))
    draw = rnorm_reveals(1, [tiny], [tiny], rng=4)
    assert draw[0] == 0.0
    zero = rnorm_reveals(1, [0.0], [0.0], rng=0)
    assert zero[0] == 0.0
    pollen = pd.DataFrame({"coordinate": [0], "A": [1], "B": [1]})
    ppe = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [draw[0], 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.02],
        }
    )
    with pytest.raises(ValueError, match="positive"):
        lov(pollen, [0, 0], {"ppes": ppe, "error": False}, stochastic=False)


def test_finite_parameters_can_overflow_the_represented_proposal() -> None:
    """A nonnegative infinite proposal is not valid downstream PPE."""
    maximum = np.finfo(float).max
    with np.errstate(over="ignore"):
        draw = rnorm_reveals(1, [maximum], [maximum], rng=0)
    assert np.isposinf(draw[0])
    pollen = pd.DataFrame({"coordinate": [0], "A": [1], "B": [1]})
    ppe = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [draw[0], 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.02],
        }
    )
    with pytest.raises(ValueError, match="finite"):
        lov(pollen, [0, 0], {"ppes": ppe, "error": False}, stochastic=False)


def test_degenerate_positive_and_impossible_proposal() -> None:
    """Zero-variance coordinates remain point masses or refuse before drawing."""
    actual = rnorm_reveals(2, [2.0, 3.0], [0.0, 0.0], rng=0, max_attempts=1)
    np.testing.assert_array_equal(actual, [2.0, 3.0])
    generator = np.random.default_rng(0)
    state = deepcopy(generator.bit_generator.state)
    with pytest.raises(ValidationError, match="impossible"):
        rnorm_reveals(2, [-1.0, 3.0], [0.0, 0.0], rng=generator, max_attempts=1)
    assert generator.bit_generator.state == state


def test_signed_zero_uncertainty_preserves_whole_vector_rng_and_input() -> None:
    positive = np.array([0.0, 0.2])
    negative = np.array([-0.0, 0.2])
    rng_positive = np.random.default_rng(523)
    rng_negative = np.random.default_rng(523)
    actual_positive = rnorm_reveals(2, [1.0, 2.0], positive, rng=rng_positive)
    actual_negative = rnorm_reveals(2, [1.0, 2.0], negative, rng=rng_negative)
    np.testing.assert_array_equal(actual_negative, actual_positive)
    assert rng_negative.bit_generator.state == rng_positive.bit_generator.state
    assert rng_negative.random() == rng_positive.random()
    assert not np.signbit(positive[0]) and np.signbit(negative[0])
    np.testing.assert_array_equal(negative[1:], [0.2])

    rng = np.random.default_rng(523)
    before = deepcopy(rng.bit_generator.state)
    with pytest.raises(ValidationError, match="cannot be negative"):
        rnorm_reveals(2, [1.0, 2.0], [-1e-12, 0.2], rng=rng)
    assert rng.bit_generator.state == before
