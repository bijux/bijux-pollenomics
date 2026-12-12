"""Publication inputs bind labeled taxon parameters before conversion."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    ValidationError,
    run_reveals_multisite,
)
from bijux_pollenomics_lra.models.publication import SINGLE_SITE_DELTA_PROFILE


def _input(
    ppe: Any, covariance: Any, fall: Any = (0.03, 0.03)
) -> MultisiteRevealsInput:
    return MultisiteRevealsInput(
        ("site",),
        ("window",),
        ("A", "B"),
        np.array([[[50, 50]]]),
        np.ones((1, 1), dtype=bool),
        np.array([[100.0]]),
        np.array([["peatland"]]),
        np.array([[0.0, 100.0]]),
        ppe,
        covariance,
        fall,
    )


def test_independent_labeled_parameter_permutations_preserve_cover_and_uncertainty() -> (
    None
):
    axis = ["A", "B"]
    ppe = pd.Series([1.0, 9.0], index=axis)
    covariance = pd.DataFrame([[0.04, 0.0], [0.0, 0.0]], index=axis, columns=axis)
    fall = pd.Series([0.03, 0.03], index=axis)
    baseline = _input(ppe.to_numpy(), covariance.to_numpy(), fall.to_numpy())
    config = PublicationRevealsConfig("century", profile=SINGLE_SITE_DELTA_PROFILE)
    expected = run_reveals_multisite(baseline, config, bootstrap_indices={})
    for changed_ppe, changed_covariance, changed_fall in (
        (ppe.iloc[::-1], covariance, fall),
        (ppe, covariance.iloc[::-1, :], fall),
        (ppe, covariance.iloc[:, ::-1], fall),
        (ppe, covariance.iloc[::-1, ::-1], fall.iloc[::-1]),
    ):
        captured = _input(changed_ppe, changed_covariance, changed_fall)
        np.testing.assert_array_equal(captured.ppe, baseline.ppe)
        np.testing.assert_array_equal(captured.ppe_covariance, baseline.ppe_covariance)
        np.testing.assert_array_equal(captured.fall_speed_m_s, baseline.fall_speed_m_s)
        actual = run_reveals_multisite(captured, config, bootstrap_indices={})
        pd.testing.assert_frame_equal(actual.cover, expected.cover, check_exact=True)
        pd.testing.assert_frame_equal(
            actual.standard_error, expected.standard_error, check_exact=True
        )
    assert expected.cover.iloc[0, 0] == pytest.approx(0.9)
    assert expected.standard_error.iloc[0, 0] == pytest.approx(0.02545584412271571)


@pytest.mark.parametrize(
    "field", ["ppe", "covariance_rows", "covariance_columns", "fall"]
)
@pytest.mark.parametrize("problem", ["duplicate", "missing", "different"])
def test_labeled_parameters_with_invalid_or_conflicting_taxa_refuse(
    field: str, problem: str
) -> None:
    axis: list[Any] = ["A", "B"]
    axis[1] = "A" if problem == "duplicate" else None if problem == "missing" else "C"
    ppe: object = pd.Series([1.0, 9.0], index=axis if field == "ppe" else ["A", "B"])
    covariance: object = pd.DataFrame(
        [[0.04, 0.0], [0.0, 0.0]],
        index=axis if field == "covariance_rows" else ["A", "B"],
        columns=axis if field == "covariance_columns" else ["A", "B"],
    )
    fall: object = pd.Series(
        [0.03, 0.03], index=axis if field == "fall" else ["A", "B"]
    )
    with pytest.raises(ValidationError, match="labels"):
        _input(ppe, covariance, fall)


def test_labeled_parameter_inputs_are_not_mutated() -> None:
    ppe = pd.Series([9.0, 1.0], index=["B", "A"])
    covariance = pd.DataFrame(
        [[0.0, 0.0], [0.0, 0.04]], index=["B", "A"], columns=["B", "A"]
    )
    before_ppe, before_covariance = ppe.copy(deep=True), covariance.copy(deep=True)
    _input(ppe, covariance)
    pd.testing.assert_series_equal(ppe, before_ppe)
    pd.testing.assert_frame_equal(covariance, before_covariance)


def test_masked_taxon_label_raises_validation_error() -> None:
    ppe = pd.Series([1.0, 9.0], index=["A", np.ma.masked])
    with pytest.raises(ValidationError, match="labels"):
        _input(ppe, np.eye(2))
