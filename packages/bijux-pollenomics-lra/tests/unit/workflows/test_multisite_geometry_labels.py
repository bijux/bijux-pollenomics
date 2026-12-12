"""Site/bin geometry is bound before labels are discarded."""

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


def inputs(radius: Any, basin: Any, available: Any) -> MultisiteRevealsInput:
    return MultisiteRevealsInput(
        ("s1", "s2"),
        ("b1", "b2"),
        ("A", "B"),
        np.array([[[50, 20], [40, 30]], [[15, 55], [25, 45]]]),
        available,
        radius,
        basin,
        np.array([[0, 100], [100, 200]]),
        np.array([1.0, 2.0]),
        np.eye(2) * 0.01,
        np.array([0.03, 0.06]),
    )


def matrices() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    kw = {"index": ["s1", "s2"], "columns": ["b1", "b2"]}
    return (
        pd.DataFrame([[100.0, 250.0], [2000.0, 1000.0]], **kw),
        pd.DataFrame([["lake", "peatland"], ["peatland", "lake"]], dtype=object, **kw),
        pd.DataFrame([[True, True], [True, True]], **kw),
    )


def test_public_consumer_preserves_independent_site_and_bin_permutations() -> None:
    radius, basin, available = matrices()
    baseline = inputs(radius.to_numpy(), basin.to_numpy(), available.to_numpy())
    config = PublicationRevealsConfig("synthetic-bp")
    draws = {
        name: np.tile([[0, 0], [0, 1], [1, 0], [1, 1]], (250, 1))
        for name in ("b1", "b2")
    }
    expected = run_reveals_multisite(baseline, config, bootstrap_indices=draws)
    for field in range(3):
        for axis in (0, 1):
            frames = list(matrices())
            frames[field] = (
                frames[field].iloc[::-1, :]
                if axis == 0
                else frames[field].iloc[:, ::-1]
            )
            original = frames[field].copy(deep=True)
            observed = inputs(*frames)
            pd.testing.assert_frame_equal(frames[field], original)
            for name in ("basin_radius_m", "basin_type", "availability"):
                np.testing.assert_array_equal(
                    getattr(observed, name), getattr(baseline, name)
                )
            actual = run_reveals_multisite(observed, config, bootstrap_indices=draws)
            pd.testing.assert_frame_equal(
                actual.cover, expected.cover, check_exact=True
            )
            pd.testing.assert_frame_equal(
                actual.standard_error, expected.standard_error, check_exact=True
            )


@pytest.mark.parametrize("field", [0, 1, 2])
@pytest.mark.parametrize("axis", [0, 1])
@pytest.mark.parametrize("labels", [["s1", "s1"], ["s1", "other"], ["s1", None]])
def test_duplicate_missing_or_foreign_axis_labels_refuse(
    field: int, axis: int, labels: list[object]
) -> None:
    frames = list(matrices())
    if axis == 1:
        labels = ["b1" if label == "s1" else label for label in labels]
    frames[field] = frames[field].set_axis(labels, axis=axis)
    with pytest.raises(ValidationError, match="labels"):
        inputs(*frames)


def test_positional_arrays_keep_order() -> None:
    radius, basin, available = matrices()
    captured = inputs(radius.to_numpy()[::-1], basin.to_numpy(), available.to_numpy())
    np.testing.assert_array_equal(captured.basin_radius_m, radius.to_numpy()[::-1])


def test_unavailable_cell_alignment_is_validated_after_reordering() -> None:
    radius, basin, available = matrices()
    radius.loc["s2", "b1"] = np.nan
    basin.loc["s2", "b1"] = None
    available.loc["s2", "b1"] = False
    counts = np.array([[[50, 20], [40, 30]], [[np.nan, np.nan], [25, 45]]])
    actual = MultisiteRevealsInput(
        ("s1", "s2"),
        ("b1", "b2"),
        ("A", "B"),
        counts,
        available.iloc[::-1],
        radius.iloc[:, ::-1],
        basin.iloc[::-1, ::-1],
        np.array([[0, 100], [100, 200]]),
        np.array([1.0, 2.0]),
        np.eye(2) * 0.01,
        np.array([0.03, 0.06]),
    )
    assert not actual.availability[1, 0]
    assert np.isnan(actual.basin_radius_m[1, 0])
    assert actual.basin_type[1, 0] is None


@pytest.mark.parametrize("field", [0, 1, 2])
def test_unsupported_labeled_structures_refuse(field: int) -> None:
    class FrameSubclass(pd.DataFrame):
        pass

    for malformed in (
        FrameSubclass(matrices()[field]),
        pd.Series([1, 2], index=["s1", "s2"]),
        matrices()[field].set_axis(pd.MultiIndex.from_tuples([("s1", 1), ("s2", 2)])),
    ):
        frames = list(matrices())
        frames[field] = malformed
        with pytest.raises(ValidationError, match="labels|labeled"):
            inputs(*frames)


def test_labeled_sources_are_detached_after_capture() -> None:
    radius, basin, available = matrices()
    captured = inputs(radius, basin, available)
    radius.iloc[0, 0] = 9000
    basin.iloc[0, 0] = "peatland"
    available.iloc[0, 0] = False
    assert captured.basin_radius_m[0, 0] == 100
    assert captured.basin_type[0, 0] == "lake"
    assert captured.availability[0, 0]


@pytest.mark.parametrize("field", [0, 1, 2])
@pytest.mark.parametrize("axis", [0, 1])
def test_masked_labels_raise_validation_error(field: int, axis: int) -> None:
    frames = list(matrices())
    first = "s1" if axis == 0 else "b1"
    frames[field] = frames[field].set_axis([first, np.ma.masked], axis=axis)
    with pytest.raises(ValidationError, match="labels"):
        inputs(*frames)
