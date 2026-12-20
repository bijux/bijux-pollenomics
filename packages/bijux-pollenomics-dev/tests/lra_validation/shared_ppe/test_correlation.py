"""Check shared-correlation primal and dual certificates and consumer scope."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from itertools import product

import numpy as np
import pytest

from bijux_pollenomics_dev.lra_validation.shared_ppe.correlation import (
    MAX_PARAMETERS,
    MAX_STATES,
    SensitivityState,
    _positive_semidefinite,
    contrast_variance_objective,
    evaluate_joint_contrasts,
    verify_bounds,
    weighted_variance_objective,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.moments import (
    window_moments,
)

I2 = ((1, 0), (0, 1))
POS = ((1, 1), (1, 1))
NEG = ((1, -1), (-1, 1))


def test_shared_matrix_versus_independent_state_matrices() -> None:
    states = (
        SensitivityState("site-a/window-1", (1, 1), Fraction(1, 2)),
        SensitivityState("site-b/window-2", (1, -1), Fraction(1, 2)),
    )
    shared = weighted_variance_objective(("PPE-a", "PPE-b"), states)
    exact = verify_bounds(shared, I2, I2, (1, 1), (1, 1))
    assert exact.objective == shared
    identity_fraction = tuple(tuple(Fraction(x) for x in row) for row in I2)
    assert exact.lower_correlation == exact.upper_correlation == identity_fraction
    assert exact.lower_dual == exact.upper_dual == (Fraction(1), Fraction(1))
    assert (exact.lower, exact.lower_primal, exact.upper_primal, exact.upper) == (
        Fraction(2),
        Fraction(2),
        Fraction(2),
        Fraction(2),
    )
    assert exact.lower_gap == exact.upper_gap == 0
    # Independently chosen correlations widen the mean from 2 to [0, 4].
    separate = []
    for index, state in enumerate(states):
        objective = weighted_variance_objective(
            shared.axes, (replace(state, weight=1),)
        )
        lower, upper = (NEG, POS) if index == 0 else (POS, NEG)
        separate.append(verify_bounds(objective, lower, upper, (0, 0), (2, 2)))
    assert sum(item.lower for item in separate) / 2 == 0
    assert sum(item.upper for item in separate) / 2 == 4
    assert all(item.lower_gap == item.upper_gap == 0 for item in separate)


def test_common_vector_contrast_and_explicit_gap() -> None:
    states = (
        SensitivityState("a", (1, 0), Fraction(1, 2)),
        SensitivityState("b", (0, 1), Fraction(1, 2)),
    )
    contrast = contrast_variance_objective(("a", "b"), states, (("a", -1), ("b", 1)))
    result = verify_bounds(contrast, I2, I2, (0, 0), (2, 2))
    assert (result.lower, result.lower_primal, result.upper_primal, result.upper) == (
        Fraction(0),
        Fraction(2),
        Fraction(2),
        Fraction(4),
    )
    assert (result.lower_gap, result.upper_gap) == (Fraction(2), Fraction(2))
    exact = verify_bounds(contrast, POS, NEG, (0, 0), (2, 2))
    assert exact.lower_gap == exact.upper_gap == 0
    with pytest.raises(ValueError, match="state order"):
        contrast_variance_objective(("a", "b"), states, (("b", -1), ("a", 1)))
    changed = weighted_variance_objective(
        ("a", "b"),
        (
            replace(states[0], weight=Fraction(3, 4)),
            replace(states[1], weight=Fraction(1, 4)),
        ),
    )
    assert (
        changed.coefficients
        != weighted_variance_objective(("a", "b"), states).coefficients
    )


def test_invalid_witnesses_and_bounded_inputs_are_refused() -> None:
    states = (SensitivityState("a", (1, 1), 1),)
    objective = weighted_variance_objective(("a", "b"), states)
    for invalid in (((1, 2), (2, 1)), ((1, 0), (0, 0)), ((1, 1), (0, 1))):
        with pytest.raises(ValueError):
            verify_bounds(objective, invalid, I2, (0, 0), (2, 2))
    with pytest.raises(ValueError, match="Dual slack"):
        verify_bounds(objective, NEG, POS, (1, 1), (2, 2))
    with pytest.raises(ValueError):
        verify_bounds(objective, POS, NEG, (0, 0), (2, 2))
    for bad in (
        (SensitivityState("a", (1, 1), Fraction(1, 2)),),
        (SensitivityState("a", (1, 1), 1), SensitivityState("a", (1, 1), 0)),
        (SensitivityState("a", (True, 1), 1),),
        (SensitivityState("a", (Fraction(1, 2**65), 1), 1),),
        tuple(
            SensitivityState(str(i), (1, 1), Fraction(1, MAX_STATES + 1))
            for i in range(MAX_STATES + 1)
        ),
    ):
        with pytest.raises(ValueError):
            weighted_variance_objective(("a", "b"), bad)
    with pytest.raises(ValueError):
        weighted_variance_objective(
            tuple(str(i) for i in range(MAX_PARAMETERS + 1)), states
        )
    nonsymmetric = replace(
        objective, coefficients=((Fraction(1), Fraction(0)), (Fraction(1), Fraction(1)))
    )
    with pytest.raises(ValueError, match="symmetric"):
        verify_bounds(nonsymmetric, I2, I2, (0, 0), (2, 2))
    forged = replace(
        objective, coefficients=((Fraction(1), Fraction(0)), (Fraction(0), Fraction(1)))
    )
    with pytest.raises(ValueError, match="declared sensitivities"):
        verify_bounds(forged, I2, I2, (0, 0), (2, 2))


def test_three_parameter_singular_and_indefinite_correlations() -> None:
    states = (SensitivityState("site/window", (1, 1, 1), 1),)
    objective = weighted_variance_objective(("a", "b", "c"), states)
    all_shared = ((1, 1, 1), (1, 1, 1), (1, 1, 1))
    zero_sum = (
        (1, Fraction(-1, 2), Fraction(-1, 2)),
        (Fraction(-1, 2), 1, Fraction(-1, 2)),
        (Fraction(-1, 2), Fraction(-1, 2), 1),
    )
    result = verify_bounds(objective, zero_sum, all_shared, (0, 0, 0), (3, 3, 3))
    assert (result.lower, result.upper) == (Fraction(0), Fraction(9))
    assert result.lower_gap == result.upper_gap == 0
    # Every entry is within [-1, 1], but these pairwise declarations conflict.
    inconsistent = ((1, 1, 1), (1, 1, -1), (1, -1, 1))
    with pytest.raises(ValueError, match="PSD"):
        verify_bounds(objective, inconsistent, all_shared, (0, 0, 0), (3, 3, 3))


def test_joint_contrasts_share_correlation_and_parameter_vector() -> None:
    states = (
        SensitivityState("site-a/window", (1, 0), Fraction(1, 2)),
        SensitivityState("site-b/window", (0, 1), Fraction(1, 2)),
    )
    first = contrast_variance_objective(
        ("a", "b"), states, (("site-a/window", 1), ("site-b/window", 1))
    )
    second = contrast_variance_objective(
        ("a", "b"), states, (("site-a/window", 1), ("site-b/window", -1))
    )
    roster = (("sum", first), ("difference", second))
    bounds = ((-1, 1), (-1, 1))
    positive = evaluate_joint_contrasts(roster, POS, bounds, (1, 1))
    negative = evaluate_joint_contrasts(roster, NEG, bounds, (1, -1))
    assert positive.values == (Fraction(2), Fraction(0))
    assert negative.values == (Fraction(0), Fraction(2))
    assert positive.covariance[0][0] == negative.covariance[1][1] == 4
    assert positive.covariance[1][1] == negative.covariance[0][0] == 0
    assert sum(positive.covariance[i][i] for i in range(2)) == 4
    assert sum(negative.covariance[i][i] for i in range(2)) == 4
    with pytest.raises(ValueError, match="outside"):
        evaluate_joint_contrasts(roster, POS, bounds, (2, 1))
    changed_states = (states[0], replace(states[1], identity="other-site/window"))
    changed = contrast_variance_objective(
        ("a", "b"), changed_states, (("site-a/window", 1), ("other-site/window", -1))
    )
    with pytest.raises(ValueError, match="same represented roster"):
        evaluate_joint_contrasts(
            (("sum", first), ("difference", changed)), POS, bounds, (1, 1)
        )


def test_three_parameter_psd_against_exact_principal_minor_oracle() -> None:
    entries = tuple(Fraction(value, 2) for value in range(-2, 3))
    for a, b, c in product(entries, repeat=3):
        matrix = ((Fraction(1), a, b), (a, Fraction(1), c), (b, c, Fraction(1)))
        determinant = 1 + 2 * a * b * c - a * a - b * b - c * c
        expected = all(1 - x * x >= 0 for x in (a, b, c)) and determinant >= 0
        assert _positive_semidefinite(matrix) is expected


def test_synthetic_existing_window_consumer_and_exact_bounds() -> None:
    axis = tuple(f"taxon-{i}" for i in range(5))
    left = window_moments((11, 8, 7, 6, 4), np.ones(5), np.ones(5), np.eye(5))
    right = window_moments((5, 9, 6, 3, 8), np.ones(5), np.ones(5), np.eye(5))
    g1, g2 = left["gradient"][0], right["gradient"][0]
    states = (
        SensitivityState(
            "site/window-a",
            tuple(Fraction.from_float(float(x)) for x in g1),
            Fraction(1, 2),
        ),
        SensitivityState(
            "site/window-b",
            tuple(Fraction.from_float(float(x)) for x in g2),
            Fraction(1, 2),
        ),
    )
    objective = contrast_variance_objective(
        axis, states, (("site/window-a", -1), ("site/window-b", 1))
    )
    matrix = objective.coefficients
    diagonal = tuple(matrix[i][i] for i in range(5))
    margins = tuple(
        sum((abs(matrix[i][j]) for j in range(5) if i != j), Fraction())
        for i in range(5)
    )
    lower = tuple(diagonal[i] - margins[i] for i in range(5))
    upper = tuple(diagonal[i] + margins[i] for i in range(5))
    identity = tuple(tuple(int(i == j) for j in range(5)) for i in range(5))
    bounds = verify_bounds(objective, identity, identity, lower, upper)
    reference = float((g2 - g1) @ (g2 - g1))
    assert float(bounds.lower_primal) == pytest.approx(reference, abs=1e-16, rel=1e-12)
    assert bounds.lower <= bounds.lower_primal <= bounds.upper
    assert bounds.lower_gap >= 0 and bounds.upper_gap >= 0
