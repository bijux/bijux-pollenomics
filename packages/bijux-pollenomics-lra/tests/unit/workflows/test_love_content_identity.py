"""LOVE outputs are checked against their computation before writing."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics_lra.api import LoveConfig, run_love
from bijux_pollenomics_lra.models.results import LoveResult
from bijux_pollenomics_lra.resources.examples import load_love_example


def _result() -> LoveResult:
    local, regional, data, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        retain_samples=True,
        analytical_cover_policy="source-raw",
    )
    return run_love(local, regional, data["ppes"], rings.iloc[8:10], config)


def test_changed_love_table_and_samples_refuse(tmp_path: Path) -> None:
    result = _result()
    result.cover["mean"].iloc[0, 0] = 123.0
    with pytest.raises(ValueError, match="LOVE computation content"):
        result.write(tmp_path / "table")
    result = _result()
    result.samples["raw_cover"][0, 0, 0] = 123.0
    with pytest.raises(ValueError, match="LOVE computation content"):
        result.write(tmp_path / "samples")
    assert not (tmp_path / "table").exists()
    assert not (tmp_path / "samples").exists()


def test_intentional_love_edit_is_labelled_unverified(tmp_path: Path) -> None:
    result = _result()
    result.cover["mean"].iloc[0, 0] = 123.0
    directory = result.write(tmp_path / "edited", allow_unverified=True)
    contract = json.loads((directory / "result_contract.json").read_text())
    assert contract["computation_content_identity"]["status"] == "unverified"
