"""Bind named regional draws to the tensor actually consumed by LOVE."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import RegionalDrawLoveConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.regional_draw_source import (
    RegionalCoverDrawSource,
    regional_parameter_sha256,
)
from bijux_pollenomics_lra.models.results import LoveResult
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local as workflow


def _inputs() -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    RegionalCoverDrawSource,
    RegionalDrawLoveConfig,
]:
    local, _, data, rings = load_love_example()
    params = data["ppes"]
    taxa = tuple(local.columns[1:])
    values = np.full((1000, len(taxa)), 1 / len(taxa))
    source = RegionalCoverDrawSource(
        values=values,
        taxon_ids=taxa,
        bin_id="bin-50",
        younger_bp=1250,
        older_bp=1750,
        draw_ids=tuple(range(1000)),
        regional_site_ids=("site-a", "site-b"),
        eligible_site_ids=("site-a", "site-b"),
        parent_manifest_sha256="a" * 64,
        draw_member_sha256="b" * 64,
        selected_tensor_sha256=sha256_object(values),
        regional_parameter_sha256=regional_parameter_sha256(
            taxa, params["ppe"].to_numpy(), params["fallspeed"].to_numpy()
        ),
    )
    config = RegionalDrawLoveConfig(
        12.9, 3, repeats=1000, stochastic=False, retain_samples=True
    )
    return local, params, rings.iloc[8:11].copy(), source, config


def _run(
    local: pd.DataFrame,
    params: pd.DataFrame,
    rings: pd.DataFrame,
    source: RegionalCoverDrawSource,
    config: RegionalDrawLoveConfig,
    ownership: str,
) -> LoveResult:
    return workflow.run_love_from_regional_draws(
        local,
        source,
        params,
        rings,
        config,
        local_site_id="local-site",
        local_sample_id="local-sample",
        input_ownership=ownership,
    )


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_changed_deepcopy_is_refused_before_love(ownership: str) -> None:
    local, params, rings, source, config = _inputs()
    changed = deepcopy(source)
    changed.values[:, 0] = 0.0
    changed.values[:, 1] = 0.2
    assert changed.selected_tensor_sha256 == source.selected_tensor_sha256
    assert sha256_object(changed.values) != source.selected_tensor_sha256
    with pytest.raises(ValidationError, match="tensor digest"):
        _run(local, params, rings, changed, config, ownership)


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
@pytest.mark.parametrize("axis", ["draw_ids", "taxon_ids"])
def test_changed_copy_axes_are_revalidated(ownership: str, axis: str) -> None:
    local, params, rings, source, config = _inputs()
    changed = deepcopy(source)
    if axis == "draw_ids":
        object.__setattr__(changed, axis, tuple(reversed(changed.draw_ids)))
        message = "draw IDs"
    else:
        object.__setattr__(
            changed, axis, (changed.taxon_ids[0],) * len(changed.taxon_ids)
        )
        message = "duplicate identifiers"
    with pytest.raises(ValidationError, match=message):
        _run(local, params, rings, changed, config, ownership)


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_unchanged_deepcopy_keeps_consumer_result_and_provenance(
    ownership: str,
) -> None:
    local, params, rings, source, config = _inputs()
    expected = _run(local, params, rings, source, config, ownership)
    result = _run(local, params, rings, deepcopy(source), config, ownership)
    np.testing.assert_array_equal(result.samples["cover"], expected.samples["cover"])
    assert result.manifest.parameters["regional_draw_source"] == source.as_provenance()


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_caller_mutation_after_capture_does_not_change_consumed_draws(
    ownership: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    local, params, rings, source, config = _inputs()
    expected = _run(local, params, rings, source, config, ownership)
    caller_copy = deepcopy(source)
    original = LOVEr

    def mutate_caller(*args: Any, **kwargs: Any) -> Any:
        captured = kwargs["draw_source"]
        assert kwargs["regional_cover_draws"] is captured.values
        assert not captured.values.flags.writeable
        caller_copy.values[:, 0] = 0.0
        caller_copy.values[:, 1] = 0.2
        return original(*args, **kwargs)

    monkeypatch.setattr(workflow, "LOVEr", mutate_caller)
    result = _run(local, params, rings, caller_copy, config, ownership)
    np.testing.assert_array_equal(result.samples["cover"], expected.samples["cover"])
    assert result.manifest.parameters["regional_draw_source"] == source.as_provenance()


@pytest.mark.parametrize(
    "change",
    ["duplicate_draw", "reordered_draw", "reordered_taxa", "parameter_revision"],
)
def test_same_shape_source_identity_changes_refuse_before_pairing(change: str) -> None:
    local, params, rings, source, config = _inputs()
    changed = deepcopy(source)
    if change == "duplicate_draw":
        object.__setattr__(changed, "draw_ids", (0, 0, *source.draw_ids[2:]))
    elif change == "reordered_draw":
        object.__setattr__(changed, "draw_ids", tuple(reversed(source.draw_ids)))
    elif change == "reordered_taxa":
        object.__setattr__(changed, "taxon_ids", tuple(reversed(source.taxon_ids)))
    else:
        object.__setattr__(changed, "regional_parameter_sha256", "c" * 64)
    assert changed.values.shape == source.values.shape
    with pytest.raises(ValidationError):
        _run(local, params, rings, changed, config, "borrowed")
