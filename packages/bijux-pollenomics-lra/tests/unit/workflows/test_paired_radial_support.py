"""Check explicit scalar-radius decisions before paired optimized models run."""

from dataclasses import replace
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    LRAResult,
    RadialSupportContract,
    RevealsConfig,
    RevealsResult,
    ValidationError,
    run_lra,
    run_lra_series,
)
from bijux_pollenomics_lra.workflows import paired


def _inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, LRAConfig]:
    pollen = pd.DataFrame({"coordinate": [1], "A": [6], "B": [4]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.02],
        }
    )
    rings = pd.DataFrame(
        {
            "inner": [6.45, 200.0, 600.0],
            "outer": [200.0, 600.0, 1000.0],
            "mean": [100.0, 400.0, 800.0],
        }
    )
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * 0.8
    contract = RadialSupportContract(
        "matched-radii-v1", "local-basin", "regional-basin", "decision-1"
    )
    config = LRAConfig(
        RevealsConfig(
            "lake", 300, iterations=1, stochastic=False, region_cutoff_m=1000
        ),
        LoveConfig(
            "optimized",
            "lake",
            300,
            12.9,
            1,
            repeats=1,
            stochastic=False,
            optimized_profile="ring-taxon-preserving",
        ),
        seed=42,
        radial_support_contract=contract,
    )
    return pollen, params, rings, config


def _run(
    pollen: pd.DataFrame, params: pd.DataFrame, rings: pd.DataFrame, config: LRAConfig
) -> LRAResult:
    return run_lra(
        pollen,
        pollen,
        params,
        rings,
        config,
        replay_candidates=np.array([[0.6, 0.4], [0.3, 0.7]]),
        input_ownership="snapshot",
    )


def test_matched_support_is_retained_in_real_paired_result_and_serialization(
    tmp_path: Path,
) -> None:
    pollen, params, rings, config = _inputs()
    result = _run(pollen, params, rings, config)
    support = result.manifest.parameters["effective_regional_extent"][
        "declared_radial_support"
    ]
    assert support["uncovered_intervals_m"] == []
    assert support["beyond_cutoff_intervals_m"] == []
    assert [ring["within_max_ring"] for ring in support["rings"]] == [
        True,
        False,
        False,
    ]
    assert support["per_output_partitions"] == [
        {
            "output_ring_index": 1,
            "local_ring_index_range_inclusive": [1, 1],
            "regional_ring_index_range_inclusive": [2, 3],
        }
    ]
    assert support["contract"]["regional_origin_id"] == "regional-basin"
    assert "does not prove geographic overlap" in support["scope"]
    output = result.write(tmp_path / "matched")
    saved = json.loads((output / "run_manifest.json").read_text())
    assert (
        saved["parameters"]["effective_regional_extent"]["declared_radial_support"]
        == support
    )


@pytest.mark.parametrize("kind", ["gap", "overrun"])
def test_matched_support_refuses_gaps_or_overrun_before_reveals(
    kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    pollen, params, rings, config = _inputs()
    if kind == "gap":
        rings.loc[1, "inner"] = 210.0
    else:
        rings.loc[2, "outer"] = 1100.0
    monkeypatch.setattr(
        paired, "run_reveals", lambda *_a, **_kw: pytest.fail("model ran")
    )
    with pytest.raises(
        ValidationError, match="uncovered intervals or extends beyond cutoff"
    ):
        _run(pollen, params, rings, config)


def test_named_comparison_records_gap_and_overrun_without_claiming_geography() -> None:
    pollen, params, rings, config = _inputs()
    rings.loc[1, "inner"] = 210.0
    rings.loc[2, "outer"] = 1100.0
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * 0.8
    contract = RadialSupportContract(
        "named-radii-comparison-v1",
        "local-basin",
        "regional-basin",
        "decision-2",
        "sensitivity",
        "Compare the stated scalar supports only",
    )
    result = _run(
        pollen, params, rings, replace(config, radial_support_contract=contract)
    )
    support = result.manifest.parameters["effective_regional_extent"][
        "declared_radial_support"
    ]
    assert support["uncovered_intervals_m"] == [[200.0, 210.0]]
    assert support["beyond_cutoff_intervals_m"] == [[1000.0, 1100.0]]
    assert support["contract"]["comparison_id"] == "sensitivity"


def test_contract_is_preserved_across_actual_series() -> None:
    pollen, params, rings, config = _inputs()
    pollen = pd.concat([pollen, pollen], ignore_index=True)
    pollen["coordinate"] = [1, 2]
    result = run_lra_series(
        pollen,
        pollen,
        params,
        rings,
        config,
        replay_candidates=np.array([[0.6, 0.4], [0.3, 0.7]]),
        input_ownership="snapshot",
    )
    assert len(result.runs) == 2
    for run in result.runs.values():
        assert (
            run.manifest.parameters["effective_regional_extent"][
                "declared_radial_support"
            ]["contract"]["decision_id"]
            == "decision-1"
        )


def test_legacy_profile_is_unmodified_and_named_comparison_needs_reason() -> None:
    pollen, params, rings, config = _inputs()
    legacy = replace(config, radial_support_contract=None)
    result = _run(pollen, params, rings, legacy)
    assert "radial_support_contract" not in legacy.as_dict()
    assert (
        "declared_radial_support"
        not in result.manifest.parameters["effective_regional_extent"]
    )
    with pytest.raises(ValidationError, match="named and interpreted"):
        RadialSupportContract(
            "named-radii-comparison-v1", "local", "regional", "decision"
        )


def test_declared_support_requires_snapshot_and_isolated_rings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pollen, params, rings, config = _inputs()
    candidates = np.array([[0.6, 0.4], [0.3, 0.7]])
    with pytest.raises(ValidationError, match="snapshot ownership"):
        run_lra(pollen, pollen, params, rings, config, replay_candidates=candidates)
    from bijux_pollenomics_lra.workflows.regional import run_reveals as original

    def mutate_caller(*args: Any, **kwargs: Any) -> RevealsResult:
        rings.loc[1, "inner"] = 210.0
        return original(*args, **kwargs)

    monkeypatch.setattr(paired, "run_reveals", mutate_caller)
    result = _run(pollen, params, rings, config)
    support = result.manifest.parameters["effective_regional_extent"][
        "declared_radial_support"
    ]
    assert support["rings"][1]["inner_m"] == 200.0
    assert (
        result.local.manifest.parameters["effective_regional_extent"][
            "love_deposition_support"
        ]["rings"][1]["inner_m"]
        == 200.0
    )
    assert rings.loc[1, "inner"] == 210.0


def test_each_optimized_output_records_its_own_local_regional_partition() -> None:
    pollen, params, rings, config = _inputs()
    result = _run(
        pollen, params, rings, replace(config, love=replace(config.love, max_ring=2))
    )
    support = result.manifest.parameters["effective_regional_extent"][
        "declared_radial_support"
    ]
    assert support["evaluated_ring_count"] == 2
    assert support["per_output_partitions"] == [
        {
            "output_ring_index": 1,
            "local_ring_index_range_inclusive": [1, 1],
            "regional_ring_index_range_inclusive": [2, 3],
        },
        {
            "output_ring_index": 2,
            "local_ring_index_range_inclusive": [1, 2],
            "regional_ring_index_range_inclusive": [3, 3],
        },
    ]
    assert len(result.local.cover["mean"]) == 2


def test_declared_support_aligns_with_ordered_ring_identity(tmp_path: Path) -> None:
    pollen, params, rings, config = _inputs()
    love = replace(config.love, max_ring=2, ring_identity_profile="ordered-ring-id-v1")
    result = _run(pollen, params, rings, replace(config, love=love))
    support = result.manifest.parameters["effective_regional_extent"][
        "declared_radial_support"
    ]
    geometry = result.local.auxiliary["ring_geometry"]
    assert result.local.cover["mean"].index.tolist() == ["ring_1", "ring_2"]
    assert geometry.index.tolist() == ["ring_1", "ring_2", "ring_3"]
    assert geometry["inner_m"].tolist() == [
        ring["inner_m"] for ring in support["rings"]
    ]
    assert [p["output_ring_index"] for p in support["per_output_partitions"]] == [1, 2]
    output = result.write(tmp_path / "paired-ring-support")
    saved = json.loads((output / "run_manifest.json").read_text())
    assert (
        saved["parameters"]["effective_regional_extent"]["declared_radial_support"]
        == support
    )
