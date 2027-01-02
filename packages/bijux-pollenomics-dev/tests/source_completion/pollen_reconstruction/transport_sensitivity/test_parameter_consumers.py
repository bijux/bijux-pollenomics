"""Inspect represented kernel behavior without qualifying source parameters."""

import numpy as np
import pytest

from bijux_pollenomics_lra.dispersal import kernels
from bijux_pollenomics_lra.models.errors import ValidationError


def test_gpm_source_zero_distance_and_positive_input_domain() -> None:
    assert kernels.gpm_values(0, 0.04, 0.12, 0.25, 2.0) == 1.0
    assert kernels.gpm_values(0, 0.05, 0.12, 0.25, 2.0) == 1.0
    with pytest.raises(ValidationError):
        kernels.gpm_values(0, 0, 0.12, 0.25, 2.0)
    with pytest.raises(ValidationError):
        kernels.gpm_values(0, 0.04, 0.12, 0.25, 0)


def test_lsm_speed_selects_discrete_tables_not_a_speed_interpolation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data: dict[str, np.ndarray] = {}
    for index in (4, 5):
        key = f"lsm_unstable_{index}"
        data[f"{key}_vertices"] = np.array([0.0, 1.0])
        data[f"{key}_values"] = np.array([float(index), float(index)])
        data[f"{key}_derivatives"] = np.array([0.0, 0.0])
        data[f"{key}_domain"] = np.array([0.0, 1.0])
    monkeypatch.setattr(kernels, "_lsm_data", lambda: data)
    kernels.lsm_model.cache_clear()
    try:
        assert kernels.lsm_model(0.041).predict(0.5) == 4.0
        assert kernels.lsm_model(0.044).predict(0.5) == 4.0
        assert kernels.lsm_model(0.046).predict(0.5) == 5.0
        with pytest.raises(ValidationError):
            kernels.lsm_model(1.0)
    finally:
        kernels.lsm_model.cache_clear()
