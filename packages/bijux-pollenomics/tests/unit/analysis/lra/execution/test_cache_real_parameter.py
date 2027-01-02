"""The real REVEALS engine invalidates a cached synthetic PPE request."""

import copy
from pathlib import Path
from unittest.mock import patch

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.execution import cache
from bijux_pollenomics_lra import api

from ..support import request_fixture


def test_changed_ppe_recomputes_real_numerical_product(tmp_path: Path) -> None:
    source = tmp_path / "input"
    source.mkdir()
    original = request_fixture(source)
    changed = copy.deepcopy(original)
    changed["parameters"][0]["ppe"] = 5
    engine = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(cache, "load_engine", return_value=engine):
        first = cache.run_lra_cached(
            original, input_root=source, cache_root=tmp_path / "cache"
        )
        warm = cache.run_lra_cached(
            original, input_root=source, cache_root=tmp_path / "cache"
        )
        other = cache.run_lra_cached(
            changed, input_root=source, cache_root=tmp_path / "cache"
        )
        independent = cache.run_lra_cached(
            changed, input_root=source, cache_root=tmp_path / "clean-cache"
        )
    assert not first.cache_hit and warm.cache_hit and not other.cache_hit
    assert first.cache_key != other.cache_key
    assert first.product == warm.product
    first_values = (
        first.product.directory / "numerical/reconstruction.csv"
    ).read_bytes()
    changed_values = (
        other.product.directory / "numerical/reconstruction.csv"
    ).read_bytes()
    assert first_values != changed_values
    assert not independent.cache_hit
    assert (
        independent.product.directory / "numerical/reconstruction.csv"
    ).read_bytes() == changed_values
