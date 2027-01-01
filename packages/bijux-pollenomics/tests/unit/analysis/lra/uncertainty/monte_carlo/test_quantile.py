"""Exact finite controls for conditional Monte Carlo quantile precision."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.uncertainty.monte_carlo.quantile import (
    DrawEvidence,
    bernoulli_cdf_failure,
    failure_bound,
    joint_failure,
    quantile_bounds,
    required_draws,
)


def test_budget_and_constant_atom_and_continuous_controls() -> None:
    epsilon, alpha = F(1, 5), F(1, 5)
    n = required_draws(epsilon, alpha)
    assert n == 113 and failure_bound(n, epsilon) <= alpha
    assert failure_bound(n - 1, epsilon) > alpha
    constant = DrawEvidence(
        "synthetic constant", n, (F(1, 3),) * n, "iid constant law", None
    )
    assert quantile_bounds(constant, F(1, 2), epsilon, alpha) == (F(1, 3), F(1, 3))
    binary = DrawEvidence(
        "synthetic Bernoulli", n, (F(0),) * 56 + (F(1),) * 57, "iid Bernoulli", None
    )
    assert quantile_bounds(binary, F(1, 2), epsilon, alpha) == (F(0), F(1))
    continuous = DrawEvidence(
        "synthetic ordered quantiles",
        n,
        tuple(F(i, n) for i in range(1, n + 1)),
        "iid uniform model premise",
        None,
    )
    assert quantile_bounds(continuous, F(1, 2), epsilon, alpha) == (
        F(34, 113),
        F(80, 113),
    )
    assert quantile_bounds(continuous, F(1, 10), epsilon, alpha)[0] == 0
    assert quantile_bounds(continuous, F(9, 10), epsilon, alpha)[1] == 1


def test_rejection_and_iid_premises_are_required() -> None:
    draws = (F(1, 2),) * 113
    assert (
        quantile_bounds(
            DrawEvidence("provided draws", 113, draws, None, None),
            F(1, 2),
            F(1, 5),
            F(1, 5),
        )
        is None
    )
    assert (
        quantile_bounds(
            DrawEvidence("selected draws", 114, draws, "iid before selection", None),
            F(1, 2),
            F(1, 5),
            F(1, 5),
        )
        is None
    )
    assert quantile_bounds(
        DrawEvidence(
            "selected draws",
            114,
            draws,
            "iid after selection",
            "selection law qualified",
        ),
        F(1, 2),
        F(1, 5),
        F(1, 5),
    ) == (F(1, 2), F(1, 2))
    assert (
        quantile_bounds(
            DrawEvidence("short sample", 2, (F(0), F(1)), "iid", None),
            F(1, 2),
            F(1, 5),
            F(1, 5),
        )
        is None
    )


def test_joint_budget_and_invalid_inputs() -> None:
    assert joint_failure((F(1, 20), F(1, 20)), F(1, 10)) == F(1, 10)
    assert joint_failure((F(1, 20), None), F(1, 10)) is None
    assert joint_failure((F(1, 10), F(1, 20)), F(1, 10)) is None
    with pytest.raises(ValueError):
        required_draws(F(0), F(1, 5))
    with pytest.raises(ValueError):
        quantile_bounds(
            DrawEvidence("x", 1, (F(0),), "iid", None), F(1), F(1, 2), F(1, 2)
        )
    with pytest.raises(ValueError):
        failure_bound(0, F(1, 2))


def test_exact_binary_empirical_cdf_failure() -> None:
    assert bernoulli_cdf_failure(4, F(1, 2), F(1, 4)) == F(1, 8)
    assert bernoulli_cdf_failure(4, F(0), F(1, 4)) == 0
    assert bernoulli_cdf_failure(4, F(1, 2), F(1, 4)) <= failure_bound(4, F(1, 4))


def test_maintained_reveals_draws_refuse_unqualified_sampling_law() -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.regional import REVEALS

    ppe = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.0, 0.0]})
    result = REVEALS(
        [10, 1, 1],
        2,
        ppe,
        deposition=[1, 1],
        stochastic=False,
        return_samples=True,
        draw_precision="unrounded-v1",
    )
    samples = result["samples"]
    assert samples.tolist() == [[50.0, 50.0], [50.0, 50.0]]
    evidence = DrawEvidence(
        "synthetic REVEALS supplied inputs, first positional taxon",
        2,
        tuple(F.from_float(float(value)) / 100 for value in samples[:, 0]),
        None,
        None,
    )
    assert quantile_bounds(evidence, F(1, 2), F(1), F(1, 2)) is None
