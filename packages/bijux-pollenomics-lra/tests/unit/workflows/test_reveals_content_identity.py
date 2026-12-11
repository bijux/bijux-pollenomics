"""REVEALS publication binds its owned snapshot to its producer receipt."""

from collections.abc import Callable
from dataclasses import replace
import json
from pathlib import Path
from typing import Any, cast

import pandas as pd
import pytest

from bijux_pollenomics_lra.api import RevealsConfig, run_reveals
from bijux_pollenomics_lra.models.results import RevealsResult
from bijux_pollenomics_lra.provenance.content_identity import seal_reveals_result
from bijux_pollenomics_lra.resources.examples import load_love_example


def _result() -> RevealsResult:
    _, regional, data, _ = load_love_example()
    return run_reveals(
        regional.iloc[:1],
        data["ppes"],
        RevealsConfig("lake", 300, iterations=2, stochastic=False, retain_samples=True),
    )


def test_changed_table_or_samples_refuse_before_creating_bundle(tmp_path: Path) -> None:
    result = _result()
    result.table.iloc[0, 2] = 123456789
    destination = tmp_path / "changed"
    with pytest.raises(ValueError, match="computation content"):
        result.write(destination)
    assert not destination.exists()
    result = _result()
    assert result.samples is not None
    result.samples[0, 0, 0] += 1
    with pytest.raises(ValueError, match="computation content"):
        result.write(destination)
    assert not destination.exists()


def test_unsealed_replacement_requires_explicit_unverified_publication(
    tmp_path: Path,
) -> None:
    result = _result()
    changed = result.table.copy()
    changed.iloc[0, 2] = 123456789
    unsealed = replace(result, table=changed)
    with pytest.raises(ValueError, match="unverified"):
        unsealed.write(tmp_path / "refused")
    dest = unsealed.write(tmp_path / "deliberate", allow_unverified=True)
    contract = json.loads((dest / "result_contract.json").read_text())
    assert contract["computation_content_identity"]["status"] == "unverified"
    assert pd.read_csv(dest / "reconstruction.csv").iloc[0, 2] == 123456789


def test_unverified_bypass_requires_a_real_boolean(tmp_path: Path) -> None:
    result = _result()
    result.table.iloc[0, 2] = 123456789
    with pytest.raises(TypeError, match="boolean"):
        result.write(tmp_path / "refused", allow_unverified=cast(Any, "false"))
    assert not (tmp_path / "refused").exists()


def test_custom_borrowed_label_preserves_computation_but_is_unverified(
    tmp_path: Path,
) -> None:
    class CustomLabel:
        def __str__(self) -> str:
            return "source"

    _, regional, data, _ = load_love_example()
    regional.index = pd.Index([CustomLabel()], dtype=object)
    result = run_reveals(
        regional,
        data["ppes"],
        RevealsConfig("lake", 300, iterations=2, stochastic=False),
    )
    with pytest.raises(ValueError, match="unverified"):
        result.write(tmp_path / "refused")
    dest = result.write(tmp_path / "legacy", allow_unverified=True)
    contract = json.loads((dest / "result_contract.json").read_text())
    assert contract["computation_content_identity"]["status"] == "unverified"


def test_snapshot_write_is_not_changed_by_caller_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _result()
    original_age = float(cast(Any, result.table.iloc[0, 2]))
    original = cast(Callable[..., Any], pd.DataFrame.to_csv)

    def mutate_caller(frame: pd.DataFrame, *args: object, **kwargs: object) -> object:
        result.table.iloc[0, 2] = 123456789
        return original(frame, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_csv", mutate_caller)
    dest = result.write(tmp_path / "snapshot")
    assert (
        float(cast(Any, pd.read_csv(dest / "reconstruction.csv").iloc[0, 2]))
        == original_age
    )
    contract = json.loads((dest / "result_contract.json").read_text())
    assert (
        contract["computation_content_identity"]["version"]
        == "lra-typed-content-sha256-v1"
    )


def test_mutable_object_cell_cannot_be_sealed_or_written_as_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, regional, data, _ = load_love_example()
    result = run_reveals(
        regional.iloc[:1],
        data["ppes"],
        RevealsConfig("lake", 300, iterations=2, stochastic=False),
        _defer_content_identity=True,
    )
    result.table = result.table.astype(object)
    shared = [1]
    cast(Any, result.table.iat)[0, 2] = shared
    seal_reveals_result(result)
    called = False

    def mutate_during_write(*args: Any, **kwargs: Any) -> None:
        nonlocal called
        called = True
        shared.append(2)

    monkeypatch.setattr(pd.DataFrame, "to_csv", mutate_during_write)
    destination = tmp_path / "aliased"
    with pytest.raises(ValueError, match="unverified"):
        result.write(destination)
    assert not called
    assert not destination.exists()
