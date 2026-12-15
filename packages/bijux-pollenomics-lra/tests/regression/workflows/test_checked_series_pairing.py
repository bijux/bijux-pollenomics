"""Exercise the series pairing owner and its optional CI shadow checker."""

from __future__ import annotations

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from typing import Any, cast

import pandas as pd
import pytest

from bijux_pollenomics_lra.api import LoveConfig, LRAConfig, RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import series
from bijux_pollenomics_lra.workflows.paired import run_lra


def _config() -> LRAConfig:
    return LRAConfig(
        RevealsConfig("lake", 300, iterations=2, stochastic=False),
        LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False),
        seed=9,
    )


def _payload(
    local: list[tuple[int, int]], regional: list[tuple[int, int]], mapping: list[int]
) -> bytes:
    def keys(values: list[tuple[int, int]]) -> list[dict[str, int]]:
        return [{"numerator": n, "denominator": d} for n, d in values]

    return json.dumps(
        {"localKeys": keys(local), "regionalKeys": keys(regional), "mapping": mapping}
    ).encode()


def _check(executable: Path, payload: bytes) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(executable)], input=payload, capture_output=True, timeout=15, check=False
    )


def test_mapping_owner_controls_actual_series_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = load_love_example()
    local = pd.concat([local, local], ignore_index=True)
    regional = pd.concat([regional, regional], ignore_index=True)
    local.iloc[:, 0] = [100.0, 200.0]
    regional.iloc[:, 0] = [200.0, 100.0]
    original_owner = series._pairing_positions
    original_run = run_lra
    checked: list[list[int]] = []
    consumed: list[tuple[float, float]] = []

    def observe_mapping(
        local_keys: list[tuple[int, int]], regional_keys: list[tuple[int, int]]
    ) -> list[int]:
        mapping = original_owner(local_keys, regional_keys)
        checked.append(mapping.copy())
        return mapping

    def observe_run(
        local_row: pd.DataFrame,
        regional_row: pd.DataFrame,
        *args: object,
        **kwargs: object,
    ) -> object:
        consumed.append(
            (
                float(cast(Any, local_row.iloc[0, 0])),
                float(cast(Any, regional_row.iloc[0, 0])),
            )
        )
        return original_run(local_row, regional_row, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(series, "_pairing_positions", observe_mapping)
    monkeypatch.setattr(series, "run_lra", observe_run)
    series.run_lra_series(local, regional, params["ppes"], rings, _config())
    assert checked == [[1, 0]]
    assert consumed == [(100.0, 100.0), (200.0, 200.0)]


def test_mapping_owner_refuses_missing_keys() -> None:
    with pytest.raises(ValidationError, match="coordinates do not match"):
        series._pairing_positions([(1, 3)], [(2, 3)])


def test_actual_series_refuses_cross_table_float_collision_before_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = load_love_example()
    first = Fraction(1, 3)
    second = first + Fraction(1, 10**30)
    assert float(first) == float(second)
    local[local.columns[0]] = pd.Series([first], index=local.index, dtype=object)
    regional[regional.columns[0]] = pd.Series(
        [second], index=regional.index, dtype=object
    )
    monkeypatch.setattr(
        series, "run_lra", lambda *args, **kwargs: pytest.fail("model ran")
    )
    with pytest.raises(ValidationError, match="coordinates do not match"):
        series.run_lra_series(local, regional, params["ppes"], rings, _config())


def test_lean_shadow_checker_for_real_series(monkeypatch: pytest.MonkeyPatch) -> None:
    selected = os.environ.get("BIJUX_LRA_PAIRING_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected)
    local, regional, params, rings = load_love_example()
    local = pd.concat([local, local], ignore_index=True)
    regional = pd.concat([regional, regional], ignore_index=True)
    local.iloc[:, 0] = [100.0, 200.0]
    regional.iloc[:, 0] = [200.0, 100.0]
    owner = series._pairing_positions
    original_run = run_lra
    checked: list[list[int]] = []
    consumed: list[tuple[float, float]] = []

    def checked_mapping(
        local_keys: list[tuple[int, int]], regional_keys: list[tuple[int, int]]
    ) -> list[int]:
        mapping = owner(local_keys, regional_keys)
        result = _check(executable, _payload(local_keys, regional_keys, mapping))
        assert result.returncode == 0 and result.stdout == b"accepted\n"
        checked.append(mapping.copy())
        return mapping

    def observe_run(
        local_row: pd.DataFrame,
        regional_row: pd.DataFrame,
        *args: object,
        **kwargs: object,
    ) -> object:
        consumed.append(
            (
                float(cast(Any, local_row.iloc[0, 0])),
                float(cast(Any, regional_row.iloc[0, 0])),
            )
        )
        return original_run(local_row, regional_row, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(series, "_pairing_positions", checked_mapping)
    monkeypatch.setattr(series, "run_lra", observe_run)
    series.run_lra_series(local, regional, params["ppes"], rings, _config())
    assert checked == [[1, 0]]
    assert consumed == [(100.0, 100.0), (200.0, 200.0)]

    def corrupted_mapping(
        local_keys: list[tuple[int, int]], regional_keys: list[tuple[int, int]]
    ) -> list[int]:
        mapping = owner(local_keys, regional_keys)
        mapping[0] = mapping[1]
        refused = _check(executable, _payload(local_keys, regional_keys, mapping))
        assert refused.returncode == 1 and refused.stdout == b"rejected\n"
        raise ValidationError("Shadow checker rejected the mapping")

    monkeypatch.setattr(series, "_pairing_positions", corrupted_mapping)
    monkeypatch.setattr(
        series, "run_lra", lambda *args, **kwargs: pytest.fail("model ran")
    )
    with pytest.raises(ValidationError, match="Shadow checker rejected"):
        series.run_lra_series(local, regional, params["ppes"], rings, _config())

    a = Fraction(1, 3)
    b = a + Fraction(1, 10**30)
    keys = [(a.numerator, a.denominator), (b.numerator, b.denominator)]
    assert float(a) == float(b)
    accepted = _check(executable, _payload(keys, keys, [0, 1]))
    assert accepted.returncode == 0 and accepted.stdout == b"accepted\n"
    for regional_keys, mapping in (
        (keys, [1, 0]),
        (keys, [0, 0]),
        (keys[:1], [0, 1]),
        (keys[::-1], [0, 1]),
        ([keys[0], keys[0]], [0, 1]),
    ):
        refused = _check(executable, _payload(keys, regional_keys, mapping))
        assert refused.returncode == 1 and refused.stdout == b"rejected\n"
    for noncanonical in ([(2, 6)], [(0, 2)], [(-2, 6)], [(1, 0)]):
        refused = _check(executable, _payload(noncanonical, noncanonical, [0]))
        assert refused.returncode == 1 and refused.stdout == b"rejected\n"
    equivalent_but_unreduced = _check(executable, _payload([(1, 3)], [(2, 6)], [0]))
    assert equivalent_but_unreduced.returncode == 1
    assert equivalent_but_unreduced.stdout == b"rejected\n"
    malformed = _check(executable, b"not-json")
    assert malformed.returncode == 1 and malformed.stdout == b"rejected\n"
