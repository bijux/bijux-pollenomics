"""Named multisite matrices must share a site and taxon roster."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.likelihood.multisite_likelihood import (
    fit_multisite_likelihood,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.multisite_counting import (
    multisite_two_taxon_counting_set,
)


def _inputs() -> dict[str, Any]:
    counts = pd.DataFrame(
        [[90, 10], [2, 18]], index=["large", "small"], columns=["A", "B"]
    )
    return {
        "counts": counts,
        "responses": pd.DataFrame(
            [[9.0, 1.0], [1.0, 9.0]], index=counts.index, columns=counts.columns
        ),
        "taxon_measured": counts > 0,
    }


@pytest.mark.parametrize("field", ["counts", "responses", "taxon_measured"])
@pytest.mark.parametrize("axis", ["site", "taxon"])
def test_each_independent_axis_permutation_matches_the_count_roster(
    field: str, axis: str
) -> None:
    frames = _inputs()
    frames[field] = (
        frames[field].iloc[::-1, :] if axis == "site" else frames[field].iloc[:, ::-1]
    )
    counts = frames["counts"]
    arrays: dict[str, Any] = {
        "counts": counts.to_numpy(),
        "responses": frames["responses"].loc[counts.index, counts.columns].to_numpy(),
        "taxon_measured": frames["taxon_measured"]
        .loc[counts.index, counts.columns]
        .to_numpy(),
    }
    expected = fit_multisite_likelihood(**arrays)
    actual = fit_multisite_likelihood(**frames)
    assert actual.converged == expected.converged
    np.testing.assert_array_equal(actual.cover, expected.cover)
    np.testing.assert_array_equal(actual.predicted, expected.predicted)
    assert multisite_two_taxon_counting_set(
        **frames
    ) == multisite_two_taxon_counting_set(**arrays)


def test_reversed_named_response_rows_do_not_change_inference() -> None:
    frames = _inputs()
    baseline = fit_multisite_likelihood(**frames)
    baseline_set = multisite_two_taxon_counting_set(**frames)
    frames["responses"] = frames["responses"].iloc[::-1]
    actual = fit_multisite_likelihood(**frames)
    assert actual.cover[0] == pytest.approx(0.5)
    np.testing.assert_array_equal(actual.cover, baseline.cover)
    assert multisite_two_taxon_counting_set(**frames) == baseline_set
    assert baseline_set.status == "nonempty"


def test_alignment_does_not_mutate_caller_frames() -> None:
    frames = _inputs()
    frames["responses"] = frames["responses"].iloc[::-1, ::-1]
    frames["taxon_measured"] = frames["taxon_measured"].iloc[:, ::-1]
    before = {name: frame.copy(deep=True) for name, frame in frames.items()}
    fit_multisite_likelihood(**frames)
    multisite_two_taxon_counting_set(**frames)
    for name in frames:
        pd.testing.assert_frame_equal(frames[name], before[name])


@pytest.mark.parametrize("field", ["counts", "responses", "taxon_measured"])
@pytest.mark.parametrize("axis", ["site", "taxon"])
@pytest.mark.parametrize("problem", ["duplicate", "missing", "different"])
def test_invalid_or_conflicting_axis_labels_refuse(
    field: str, axis: str, problem: str
) -> None:
    frames = _inputs()
    frame = frames[field]
    values: list[Any] = list(frame.index if axis == "site" else frame.columns)
    values[1] = (
        values[0]
        if problem == "duplicate"
        else None
        if problem == "missing"
        else "unknown"
    )
    if axis == "site":
        frame.index = values
    else:
        frame.columns = values
    for function in (fit_multisite_likelihood, multisite_two_taxon_counting_set):
        with pytest.raises(ValidationError, match="labels"):
            function(**frames)


@pytest.mark.parametrize("field", ["counts", "responses", "taxon_measured"])
def test_mixed_labeled_and_positional_inputs_refuse(field: str) -> None:
    frames: dict[str, Any] = _inputs()
    frames[field] = frames[field].to_numpy()
    for function in (fit_multisite_likelihood, multisite_two_taxon_counting_set):
        with pytest.raises(ValidationError, match="three ordinary DataFrames"):
            function(**frames)


def test_reordered_mask_still_refuses_unmeasured_cells() -> None:
    frames = _inputs()
    mask = deepcopy(frames["taxon_measured"])
    mask.loc["large", "A"] = False
    frames["taxon_measured"] = mask.iloc[::-1, ::-1]
    for function in (fit_multisite_likelihood, multisite_two_taxon_counting_set):
        with pytest.raises(ValidationError, match="explicitly measured"):
            function(**frames)


def test_all_positional_arrays_preserve_existing_results() -> None:
    frames = _inputs()
    arrays: dict[str, Any] = {name: value.to_numpy() for name, value in frames.items()}
    fit = fit_multisite_likelihood(**arrays)
    assert fit.cover[0] == pytest.approx(0.5)
    assert multisite_two_taxon_counting_set(**arrays).status == "nonempty"
