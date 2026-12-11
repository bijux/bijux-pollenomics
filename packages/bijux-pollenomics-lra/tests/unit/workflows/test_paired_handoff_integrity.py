"""Paired serialization binds retained regional draws to the LOVE handoff."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
)
from bijux_pollenomics_lra.models.results import LRAResult
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.paired import run_lra


def _result(*, retain: bool = True, coupled: bool = True) -> LRAResult:
    local, regional, data, rings = load_love_example()
    config = LRAConfig(
        RevealsConfig(
            "lake", 300, iterations=3, stochastic=False, retain_samples=retain
        ),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=3,
            stochastic=False,
            analytical_cover_policy="source-raw",
        ),
        seed=42,
        couple_regional_draws=coupled,
    )
    return run_lra(
        local, regional, data["ppes"], rings, config, input_ownership="snapshot"
    )


def test_valid_retained_handoff_roundtrips(tmp_path: Path) -> None:
    result = _result()
    directory = result.write(tmp_path / "paired")
    with np.load(directory / "regional_reveals/monte_carlo_samples.npz") as archive:
        expected = result.local.manifest.inputs["regional_cover_draws"]
        assert sha256_object(archive["cover"][0, :3, :] / 100) == expected


def test_stale_retained_draw_refuses_before_output(tmp_path: Path) -> None:
    result = _result()
    assert result.regional.samples is not None
    result.regional.samples[0, 0, 0] += 1
    destination = tmp_path / "paired"
    with pytest.raises(ValueError, match="regional.*handoff"):
        result.write(destination)
    assert not destination.exists()


def test_changed_child_manifest_refuses_before_output(tmp_path: Path) -> None:
    result = _result()
    result.regional.manifest = replace(
        result.regional.manifest,
        parameters={**result.regional.manifest.parameters, "injected": "changed"},
    )
    destination = tmp_path / "paired"
    with pytest.raises(ValueError, match="manifest"):
        result.write(destination)
    assert not destination.exists()


def test_missing_retained_draws_refuse_before_output(tmp_path: Path) -> None:
    result = _result()
    result.regional.samples = None
    destination = tmp_path / "paired"
    with pytest.raises(ValueError, match="retained"):
        result.write(destination)
    assert not destination.exists()


def test_nonretained_and_uncoupled_legacy_paths_are_preserved(tmp_path: Path) -> None:
    nonretained = _result(retain=False)
    assert nonretained.regional.samples is None
    nonretained.write(tmp_path / "nonretained")
    uncoupled = _result(coupled=False)
    assert uncoupled.regional.samples is not None
    uncoupled.regional.samples[0, 0, 0] += 1
    uncoupled.write(tmp_path / "uncoupled")


def test_writer_uses_verified_snapshot_if_source_changes_during_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _result()
    assert result.regional.samples is not None
    source = result.regional.samples
    expected = source.copy()
    original: Any = np.savez_compressed

    def mutate(file: Any, **arrays: np.ndarray) -> None:
        source[0, 0, 0] += 1
        original(file, **arrays)

    monkeypatch.setattr(np, "savez_compressed", mutate)
    directory = result.write(tmp_path / "paired")
    with np.load(directory / "regional_reveals/monte_carlo_samples.npz") as archive:
        np.testing.assert_array_equal(archive["cover"], expected)


def test_typed_handoff_identity_is_also_required(tmp_path: Path) -> None:
    result = _result()
    params = deepcopy(result.local.manifest.parameters)
    params["typed_input_identity"]["digests"]["regional_cover_draws"] = "0" * 64
    result.local.manifest = replace(result.local.manifest, parameters=params)
    result.manifest = replace(
        result.manifest,
        parameters={
            **result.manifest.parameters,
            "local_child_manifest_sha256": sha256_object(
                result.local.manifest.scientific_identity()
            ),
        },
    )
    destination = tmp_path / "paired"
    with pytest.raises(ValueError, match="regional.*handoff"):
        result.write(destination)
    assert not destination.exists()


def test_short_retained_handoff_refuses_before_output(tmp_path: Path) -> None:
    result = _result()
    assert result.regional.samples is not None
    result.regional.samples = result.regional.samples[:, :1, :]
    destination = tmp_path / "paired"
    with pytest.raises(ValueError, match="handoff sample axes"):
        result.write(destination)
    assert not destination.exists()


def test_uncoupled_nonfloat_samples_preserve_legacy_writer_behavior(
    tmp_path: Path,
) -> None:
    result = _result(coupled=False)
    result.regional.samples = np.array([[[1, 2]]], dtype=int)
    destination = result.write(tmp_path / "uncoupled-integer")
    with np.load(destination / "regional_reveals/monte_carlo_samples.npz") as archive:
        np.testing.assert_array_equal(archive["cover"], result.regional.samples)


def test_legacy_manifest_without_handoff_preserves_existing_writer(
    tmp_path: Path,
) -> None:
    result = _result()
    parameters = dict(result.manifest.parameters)
    parameters.pop("regional_draw_handoff")
    parameters.pop("regional_child_manifest_sha256")
    parameters.pop("local_child_manifest_sha256")
    result.manifest = replace(result.manifest, parameters=parameters)
    result.regional.samples = np.array([[[1, 2]]], dtype=int)
    destination = result.write(tmp_path / "legacy")
    with np.load(destination / "regional_reveals/monte_carlo_samples.npz") as archive:
        np.testing.assert_array_equal(archive["cover"], result.regional.samples)


def test_deleting_handoff_marker_does_not_downgrade_current_result(
    tmp_path: Path,
) -> None:
    result = _result()
    parameters = dict(result.manifest.parameters)
    parameters.pop("regional_draw_handoff")
    result.manifest = replace(result.manifest, parameters=parameters)
    assert result.regional.samples is not None
    result.regional.samples[0, 0, 0] += 1
    destination = tmp_path / "downgraded"
    with pytest.raises(ValueError, match="handoff declaration is missing"):
        result.write(destination)
    assert not destination.exists()


def test_false_handoff_marker_cannot_hide_mutated_regional_draw(tmp_path: Path) -> None:
    result = _result()
    result.manifest = replace(
        result.manifest,
        parameters={**result.manifest.parameters, "regional_draw_handoff": False},
    )
    assert result.regional.samples is not None
    result.regional.samples[0, 0, 0] += 1
    destination = tmp_path / "false-handoff"
    with pytest.raises(ValueError, match="handoff declaration contradicts"):
        result.write(destination)
    assert not destination.exists()
