"""Shared local realizations preserve repeat identity across both draw inputs."""

from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import ValidationError, run_love

from .test_love_shared_local_draws import _inputs


def _draws() -> tuple[pd.DataFrame, pd.DataFrame]:
    local, _, params, _, _ = _inputs()
    taxa = list(local.columns[1:])
    count_values = np.tile(local.iloc[0, 1:].to_numpy(dtype=float), (2, 1))
    count_values[0, 0] *= 3
    count_values[1, 1] *= 3
    ppe_values = np.tile(params["ppe"].to_numpy(dtype=float), (2, 1))
    ppe_values[0, 0] *= 2
    ppe_values[1, 1] *= 2
    return (
        pd.DataFrame(count_values, index=["a", "b"], columns=taxa),
        pd.DataFrame(ppe_values, index=["a", "b"], columns=taxa),
    )


def _run(counts: Any, ppe: Any, ownership: str, policy: str) -> Any:
    local, regional, params, rings, config = _inputs()
    return run_love(
        local,
        regional,
        params,
        rings,
        replace(config, analytical_cover_policy=policy),
        local_count_draws=counts,
        local_ppe_draws=ppe,
        regional_cover_draws=np.full(
            (2, len(local.columns) - 1), 1 / (len(local.columns) - 1)
        ),
        input_ownership=ownership,
    )


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
@pytest.mark.parametrize("policy", ["source-raw", "clip-and-renormalize"])
def test_independent_repeat_reorderings_preserve_each_ring_and_output(
    ownership: str, policy: str
) -> None:
    counts, ppe = _draws()
    before_counts, before_ppe = counts.copy(deep=True), ppe.copy(deep=True)
    expected = _run(counts, ppe, ownership, policy)
    ppe_reordered = _run(counts, ppe.iloc[::-1], ownership, policy)
    counts_reordered = _run(counts.iloc[::-1], ppe, ownership, policy)
    for key in ("raw_cover", "cover", "local_counts", "local_ppe"):
        np.testing.assert_array_equal(ppe_reordered.samples[key], expected.samples[key])
        np.testing.assert_array_equal(
            counts_reordered.samples[key][::-1], expected.samples[key]
        )
    positional = _run(counts.to_numpy(), ppe.to_numpy(), ownership, policy)
    for key in ("raw_cover", "cover", "local_counts", "local_ppe"):
        np.testing.assert_array_equal(positional.samples[key], expected.samples[key])
    pd.testing.assert_frame_equal(counts, before_counts)
    pd.testing.assert_frame_equal(ppe, before_ppe)


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
@pytest.mark.parametrize("field", ["counts", "ppe"])
@pytest.mark.parametrize(
    "problem",
    ["duplicate", "missing", "different", "taxa", "masked", "mixed", "generated"],
)
def test_unpairable_local_draws_refuse(
    ownership: str, field: str, problem: str
) -> None:
    counts, ppe = _draws()
    current = counts if field == "counts" else ppe
    count_arg: Any = counts
    ppe_arg: Any = ppe
    if problem == "duplicate":
        current.index = ["a", "a"]
    elif problem == "missing":
        current.index = ["a", None]
    elif problem == "different":
        current.index = ["a", "c"]
    elif problem == "taxa":
        current.columns = list(reversed(current.columns))
    elif problem == "masked":
        current.index = ["a", np.ma.masked]
    elif problem == "mixed":
        if field == "counts":
            count_arg = counts.to_numpy()
        else:
            ppe_arg = ppe.to_numpy()
    elif field == "counts":
        count_arg = None
    else:
        ppe_arg = None
    with pytest.raises(ValidationError):
        _run(count_arg, ppe_arg, ownership, "source-raw")


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
@pytest.mark.parametrize("field", ["counts", "ppe"])
def test_masked_positional_draws_are_not_accepted(ownership: str, field: str) -> None:
    counts, ppe = _draws()
    count_values, ppe_values = counts.to_numpy(), ppe.to_numpy()
    mask = np.zeros(count_values.shape, dtype=bool)
    mask[0, 0] = True
    if field == "counts":
        count_values = np.ma.array(count_values, mask=mask)
    else:
        ppe_values = np.ma.array(ppe_values, mask=mask)
    with pytest.raises(ValidationError):
        _run(count_values, ppe_values, ownership, "source-raw")


def test_snapshot_rejects_labeled_draw_metadata() -> None:
    counts, ppe = _draws()
    ppe.attrs["context"] = "unowned"
    with pytest.raises(ValidationError, match="metadata"):
        _run(counts, ppe, "snapshot", "source-raw")
