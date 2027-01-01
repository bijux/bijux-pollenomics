"""Finite exact missing-source controls, without causal attribution."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.source_attribution.missing_source import (
    Candidate,
    LinearExperiment,
    minimum_missing_source,
)


def test_separated_source_has_sharp_minimum_and_attaining_witness() -> None:
    experiment = LinearExperiment(
        ("a", "b"), ((F(1),), (F(0),)), (F(0), F(1)), (F(1), F(1)), (F(0), F(0))
    )
    candidates = tuple(Candidate((F(1),), F(x)) for x in range(3))
    result = minimum_missing_source(experiment, candidates)
    assert result is not None and result.amplitude == 1
    assert result.witness == candidates[1] and result.feasible == (candidates[1],)
    assert minimum_missing_source(experiment, candidates[:1]) is None


def test_allowed_noise_and_overlapping_columns_can_explain_the_same_residual() -> None:
    noise = LinearExperiment(
        ("a", "b"), ((F(1),), (F(0),)), (F(0), F(1)), (F(1), F(1)), (F(0), F(1))
    )
    noise_result = minimum_missing_source(noise, (Candidate((F(1),), F(0)),))
    assert noise_result is not None and noise_result.amplitude == 0
    overlap = LinearExperiment(("a",), ((F(1), F(0)),), (F(1),), (F(1),), (F(0),))
    states = (Candidate((F(1), F(0)), F(0)), Candidate((F(0), F(1)), F(1)))
    result = minimum_missing_source(overlap, states)
    assert result is not None and result.amplitude == 0 and result.feasible == states


def test_unsupported_error_and_unmatched_axes_are_refused() -> None:
    with pytest.raises(ValueError, match="error budget"):
        LinearExperiment(("a",), ((F(1),),), (F(1),), (F(1),), ())
    with pytest.raises(ValueError, match="simplex"):
        Candidate((F(2),), F(0))
    with pytest.raises(ValueError, match="error budget"):
        LinearExperiment(("a",), ((F(1),),), (F(1),), (F(1),), (F(-1),))
