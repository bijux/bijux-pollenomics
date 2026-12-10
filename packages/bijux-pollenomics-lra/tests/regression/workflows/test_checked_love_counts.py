"""Exercise analytical LOVE with an optional exact-count shadow checker."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.reconstruction import analytical


def _request(executable: Path, payload: object) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(executable)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )


def _sample() -> pd.DataFrame:
    return pd.DataFrame([[0.5, 2**53 + 2, 1]], columns=["age", "A", "B"], dtype=object)


def _parameters() -> dict[str, object]:
    return {
        "ppes": pd.DataFrame(
            {
                "Taxon": ["A", "B"],
                "fallspeed": [0.02, 0.04],
                "ppe": [1.0, 2.0],
                "ppe.error": [0, 0],
            }
        ),
        "error": False,
    }


def test_exact_counts_shadow_actual_analytical_love(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_COUNT_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected)
    original_sample_counts = analytical.sample_counts  # type: ignore[attr-defined]
    original_lov_arrays = analytical._lov_arrays
    checked: list[list[int]] = []
    consumed: list[list[int]] = []

    def capture(table: Any, name: str = "pollen") -> Any:
        assert isinstance(table, pd.DataFrame)
        labels = table.columns[1:].tolist()
        source = table.iloc[0, 1:].tolist()
        assert labels == ["A", "B"]
        assert all(type(value) is int and value >= 0 for value in source)
        result = original_sample_counts(table, name)
        counts, taxa, _ = result
        assert taxa == labels
        assert all(np.isfinite(value) and value.is_integer() for value in counts)
        recovered = [int(value) for value in counts]
        request = {"source": source, "observed": recovered, "total": sum(source)}
        response = _request(executable, request)
        assert response.returncode == 0 and response.stdout == b"accepted\n"
        checked.append(recovered)
        return result

    def observe(observed: np.ndarray, *args: Any, **kwargs: Any) -> Any:
        consumed.append([int(value) for value in observed])
        return original_lov_arrays(observed, *args, **kwargs)

    monkeypatch.setattr(analytical, "sample_counts", capture)
    monkeypatch.setattr(analytical, "_lov_arrays", observe)
    result = analytical.lov(_sample(), [0, 0], _parameters(), stochastic=False)
    assert result.shape == (2,)
    assert checked == consumed == [[2**53 + 2, 1]]
    assert int(np.sum(np.array(checked[0], dtype=float))) != sum(checked[0])

    valid = {"source": checked[0], "observed": checked[0], "total": sum(checked[0])}
    for invalid in (
        {**valid, "observed": [2**53 + 2, 2]},
        {**valid, "total": sum(checked[0]) + 1},
        {**valid, "observed": [1, 2**53 + 2]},
        {**valid, "observed": [2**53 + 2]},
        {**valid, "observed": [True, 1]},
        {**valid, "observed": [1.5, 1]},
        {**valid, "observed": [-1, 1]},
        {**valid, "observed": [None, 1]},
        {"source": checked[0], "observed": checked[0]},
    ):
        response = _request(executable, invalid)
        assert response.returncode != 0 and response.stdout == b"rejected\n"
