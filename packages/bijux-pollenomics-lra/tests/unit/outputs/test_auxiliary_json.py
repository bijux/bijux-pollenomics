"""Exercise finite JSON through the actual result publication boundaries."""

from dataclasses import replace
import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    run_reveals_multisite,
)
from bijux_pollenomics_lra.models.results import LoveResult
from bijux_pollenomics_lra.optimization.solver import OptimizationResult
from bijux_pollenomics_lra.outputs.checksums import _validate_checksum_tree
from bijux_pollenomics_lra.outputs.json_values import (
    encode_json as original_encode_json,
)
from bijux_pollenomics_lra.provenance.content_identity import (
    seal_love_result,
    seal_multisite_result,
)
from bijux_pollenomics_lra.provenance.manifest import RunManifest


def _strict(path: Path) -> Any:
    def pairs(rows: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in rows:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    def invalid(token: str) -> None:
        raise ValueError(token)

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=pairs,
        parse_constant=invalid,
    )


def _love(value: object) -> LoveResult:
    return LoveResult(
        method="analytical",
        cover={"mean": pd.DataFrame([[1.0]], index=[1.0], columns=["taxon"])},
        manifest=RunManifest(
            algorithm="synthetic", parameters={}, inputs={}, stochastic=False, seed=None
        ),
        auxiliary={"probe": value},
    )


def test_love_writer_reopens_finite_numpy_values_with_checksum(tmp_path: Path) -> None:
    result = _love(
        {
            "native": [None, True, "å"],
            "scalar": np.int64(7),
            "array": np.array([1.0, 2.0]),
        }
    )
    result.samples = {"draws": np.array([[1.0, 2.0]])}
    seal_love_result(result)
    expected_manifest = result.manifest.write(
        tmp_path / "expected-manifest.json"
    ).read_bytes()
    expected_identity = result._content_identity
    destination = result.write(tmp_path / "love")
    assert _strict(destination / "aux_probe.json") == {
        "native": [None, True, "å"],
        "scalar": 7,
        "array": [1.0, 2.0],
    }
    _validate_checksum_tree(destination)
    with np.load(destination / "monte_carlo_samples.npz", allow_pickle=False) as arrays:
        np.testing.assert_array_equal(arrays["draws"], [[1.0, 2.0]])
    assert (destination / "run_manifest.json").read_bytes() == expected_manifest
    assert result._content_identity == expected_identity


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        {1: "int", "1": "str"},
        np.array([float("nan")]),
    ],
)
def test_sealed_love_writer_refuses_nonfinite_or_ambiguous_values(
    tmp_path: Path, value: object
) -> None:
    result = _love(value)
    seal_love_result(result)
    destination = tmp_path / "love"
    with pytest.raises((TypeError, ValueError)):
        result.write(destination)
    assert not destination.exists()
    assert len(list(tmp_path.glob(".love.staging-*"))) == 1


def test_unverified_love_writer_refuses_unsupported_values(tmp_path: Path) -> None:
    destination = tmp_path / "love"
    with pytest.raises(TypeError, match="Unsupported auxiliary JSON"):
        _love(object()).write(destination, allow_unverified=True)
    assert not destination.exists()


@pytest.mark.parametrize("value", ["\ud800", {"\ud800": 1}, {"value": float("nan")}])
def test_unverified_love_writer_refuses_nonfinite_or_invalid_utf8(
    tmp_path: Path, value: object
) -> None:
    destination = tmp_path / "love"
    with pytest.raises(ValueError):
        _love(value).write(destination, allow_unverified=True)
    assert not destination.exists()


def test_optimizer_diagnostic_nonfinite_refuses_before_publication(
    tmp_path: Path,
) -> None:
    result = _love(None)
    result.diagnostics = [
        OptimizationResult(
            x=np.array([1.0]),
            fun=float("nan"),
            nit=1,
            nfev=1,
            success=True,
            message="synthetic",
            algorithm="synthetic",
        )
    ]
    seal_love_result(result)
    destination = tmp_path / "love"
    with pytest.raises(ValueError, match="finite"):
        result.write(destination)
    assert not destination.exists()


def test_optimizer_diagnostic_reopens_finite_numpy_scalar(tmp_path: Path) -> None:
    result = _love(None)
    result.diagnostics = [
        OptimizationResult(
            x=np.array([1.0]),
            fun=1.5,
            nit=cast(Any, np.int64(1)),
            nfev=1,
            success=True,
            message="synthetic",
            algorithm="synthetic",
        )
    ]
    seal_love_result(result)
    destination = result.write(tmp_path / "love")
    assert _strict(destination / "optimizer_diagnostics.json")[0]["nit"] == 1
    _validate_checksum_tree(destination)


@pytest.mark.parametrize("allow_unverified", [False, True])
@pytest.mark.parametrize(
    "vector",
    [
        np.ma.array([1.0], mask=[True]),
        np.array([1.0], dtype=object),
        np.empty((0, 2)),
    ],
    ids=["masked", "object", "empty-shape"],
)
def test_unsupported_optimizer_vector_refuses_before_publication(
    tmp_path: Path, allow_unverified: bool, vector: np.ndarray
) -> None:
    result = _love(None)
    result.diagnostics = [
        OptimizationResult(
            x=vector,
            fun=1.5,
            nit=1,
            nfev=1,
            success=True,
            message="synthetic",
            algorithm="synthetic",
        )
    ]
    if not allow_unverified:
        seal_love_result(result)
    destination = tmp_path / "love"
    with pytest.raises((TypeError, ValueError)):
        result.write(destination, allow_unverified=allow_unverified)
    assert not destination.exists()
    assert len(list(tmp_path.glob(".love.staging-*"))) == 1


def _multisite(publication_inputs: MultisiteRevealsInput) -> Any:
    draws = {"recent": np.tile([[0, 0], [0, 1], [1, 0], [1, 1]], (250, 1))}
    return run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws,
    )


def test_actual_multisite_producer_writes_strict_diagnostics(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = _multisite(publication_inputs)
    destination = result.write(tmp_path / "multisite")
    assert _strict(destination / "diagnostics.json") == result.diagnostics
    _validate_checksum_tree(destination)


def test_multisite_diagnostics_use_one_finite_snapshot(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.outputs import publication

    result = replace(
        _multisite(publication_inputs),
        diagnostics=[{"reason": "synthetic", "value": np.int64(7)}],
    )
    seal_multisite_result(result)
    calls: list[object] = []

    def encode(value: object) -> str:
        calls.append(value)
        return original_encode_json(value)

    monkeypatch.setattr(publication, "encode_json", encode)
    destination = result.write(tmp_path / "multisite")
    assert len(calls) == 1
    assert _strict(destination / "diagnostics.json") == [
        {"reason": "synthetic", "value": 7}
    ]
    _validate_checksum_tree(destination)


def test_multisite_nonfinite_diagnostic_refuses(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = replace(
        _multisite(publication_inputs),
        diagnostics=[{"reason": "synthetic", "value": float("nan")}],
    )
    seal_multisite_result(result)
    destination = tmp_path / "multisite"
    with pytest.raises(ValueError, match="finite"):
        result.write(destination)
    assert not destination.exists()
