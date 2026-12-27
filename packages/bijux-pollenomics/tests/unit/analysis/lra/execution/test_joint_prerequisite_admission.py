"""Preflight and paired execution share the same declared prerequisites."""

from pathlib import Path
from unittest.mock import patch

import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics_lra import api

from ..support import request_fixture


def _binding() -> EngineBinding:
    return EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)


@pytest.mark.parametrize(
    "change", ["uncoupled", "wrong_width", "wrong_repeats", "no_shared", "nonpositive"]
)
def test_preflight_refuses_unsupported_joint_ppe_before_execution(
    tmp_path: Path, change: str
) -> None:
    request = request_fixture(tmp_path, "lra")
    config = request["configuration"]
    config["love"]["local_draw_profile"] = "shared-local-repeat-v1"
    config["joint_ppe_draws"] = [[2, 4], [4, 3]]
    if change == "uncoupled":
        config["couple_regional_draws"] = False
    elif change == "wrong_width":
        config["joint_ppe_draws"] = [[2], [4]]
    elif change == "wrong_repeats":
        config["love"]["repeats"] = 3
    elif change == "no_shared":
        del config["love"]["local_draw_profile"]
    else:
        config["joint_ppe_draws"][0][0] = 0
    with (
        patch.object(service, "load_engine", return_value=_binding()),
        pytest.raises(LRARefusal),
    ):
        service.validate_lra_inputs(request, input_root=tmp_path)


def test_standalone_landclim_profile_refuses_before_execution(tmp_path: Path) -> None:
    request = request_fixture(tmp_path, "love")
    request["configuration"]["love"].update(
        distance_weighting="gpm neutral",
        fall_speed_profile="landclimii-2016-gpm-neutral-analytical-v1",
    )
    with (
        patch.object(service, "load_engine", return_value=_binding()),
        pytest.raises(LRARefusal),
    ):
        service.validate_lra_inputs(request, input_root=tmp_path)


def test_standalone_shared_local_profile_remains_valid(tmp_path: Path) -> None:
    request = request_fixture(tmp_path, "love")
    request["configuration"]["love"]["local_draw_profile"] = "shared-local-repeat-v1"
    with patch.object(service, "load_engine", return_value=_binding()):
        service.validate_lra_inputs(request, input_root=tmp_path)
        result = service.run_lra_request(
            request, input_root=tmp_path, destination=tmp_path / "product"
        )
    assert result.directory.is_dir()


def test_coupled_landclim_profile_receives_regional_draws(tmp_path: Path) -> None:
    request = request_fixture(tmp_path, "lra")
    request["configuration"]["reveals"]["distance_weighting"] = "gpm neutral"
    request["configuration"]["love"].update(
        distance_weighting="gpm neutral",
        fall_speed_profile="landclimii-2016-gpm-neutral-analytical-v1",
    )
    with patch.object(service, "load_engine", return_value=_binding()):
        service.validate_lra_inputs(request, input_root=tmp_path)
        result = service.run_lra_request(
            request, input_root=tmp_path, destination=tmp_path / "product"
        )
    assert result.directory.is_dir()
