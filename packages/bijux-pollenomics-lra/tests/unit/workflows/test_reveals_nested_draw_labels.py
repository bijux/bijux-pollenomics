"""Preserve taxon identity for per-sample REVEALS draw matrices."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import RevealsConfig, ValidationError, run_reveals
from bijux_pollenomics_lra.models.results import RevealsResult
from bijux_pollenomics_lra.resources.examples import load_love_example


def inputs() -> tuple[pd.DataFrame, pd.DataFrame, RevealsConfig]:
    _, pollen, values, _ = load_love_example()
    return (
        pd.concat([pollen, pollen], ignore_index=True),
        values["ppes"],
        RevealsConfig("lake", 300, iterations=2, stochastic=False, retain_samples=True),
    )


def run_with_draws(
    pollen: pd.DataFrame,
    params: pd.DataFrame,
    config: RevealsConfig,
    draw_name: str,
    draws: object,
    ownership: str = "borrowed",
) -> RevealsResult:
    return run_reveals(
        pollen,
        params,
        config,
        ppe_draws=draws if draw_name == "ppe_draws" else None,
        pollen_draws=draws if draw_name == "pollen_draws" else None,
        input_ownership=ownership,
    )


@pytest.mark.parametrize("draw_name", ["ppe_draws", "pollen_draws"])
@pytest.mark.parametrize("case", ["reordered", "duplicate", "mixed"])
def test_borrowed_nested_labelled_draws_refuse_ambiguous_axes(
    draw_name: str, case: str
) -> None:
    pollen, params, config = inputs()
    taxa = list(pollen.columns[1:])
    frames: list[object] = [
        pd.DataFrame(np.tile(np.arange(1, len(taxa) + 1), (2, 1)), columns=taxa)
        for _ in range(2)
    ]
    if case == "reordered":
        frames[1] = frames[1][list(reversed(taxa))]  # type: ignore[index]
    elif case == "duplicate":
        frames[1] = pd.DataFrame(
            np.ones((2, len(taxa))), columns=[taxa[0], taxa[0], *taxa[2:]]
        )
    else:
        frames[1] = np.ones((2, len(taxa)))
    with pytest.raises(ValidationError, match="taxon labels|mix"):
        run_with_draws(pollen, params, config, draw_name, frames)


@pytest.mark.parametrize("draw_name", ["ppe_draws", "pollen_draws"])
def test_borrowed_nested_matching_labels_preserve_positional_result(
    draw_name: str,
) -> None:
    pollen, params, config = inputs()
    taxa = list(pollen.columns[1:])
    values = np.arange(1, 1 + 4 * len(taxa), dtype=float).reshape(2, 2, len(taxa))
    frames = [pd.DataFrame(values[index], columns=taxa) for index in range(2)]
    labelled = run_with_draws(pollen, params, config, draw_name, frames)
    positional = run_with_draws(pollen, params, config, draw_name, values)
    np.testing.assert_array_equal(labelled.samples, positional.samples)


@pytest.mark.parametrize("draw_name", ["ppe_draws", "pollen_draws"])
def test_snapshot_refuses_nested_dataframes_without_discarding_labels(
    draw_name: str,
) -> None:
    pollen, params, config = inputs()
    taxa = list(pollen.columns[1:])
    frames = [pd.DataFrame(np.ones((2, len(taxa))), columns=taxa) for _ in range(2)]
    with pytest.raises(ValidationError, match="snapshot"):
        run_with_draws(pollen, params, config, draw_name, frames, "snapshot")


@pytest.mark.parametrize("draw_name", ["ppe_draws", "pollen_draws"])
def test_nested_series_cannot_discard_taxon_labels(draw_name: str) -> None:
    pollen, params, config = inputs()
    taxa = list(pollen.columns[1:])
    rows = [
        [
            pd.Series(np.arange(1, len(taxa) + 1), index=list(reversed(taxa)))
            for _ in range(2)
        ]
        for _ in range(2)
    ]
    with pytest.raises(ValidationError, match="nested taxon labels"):
        run_with_draws(pollen, params, config, draw_name, rows)


@pytest.mark.parametrize("draw_name", ["ppe_draws", "pollen_draws"])
def test_nested_positional_lists_remain_supported(draw_name: str) -> None:
    pollen, params, config = inputs()
    values = np.arange(1, 1 + 4 * (pollen.shape[1] - 1), dtype=float).reshape(2, 2, -1)
    actual = run_with_draws(pollen, params, config, draw_name, values.tolist())
    expected = run_with_draws(pollen, params, config, draw_name, values)
    np.testing.assert_array_equal(actual.samples, expected.samples)
