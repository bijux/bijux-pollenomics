"""Characterize request, allocation and source-draw endpoint contracts."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.lra import publication_draws
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs.regional_draw_love import (
    read_request_regional_draw_source,
    validate_regional_draw_love_request,
)
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.uncertainty.admission import admit
from bijux_pollenomics.analysis.lra.uncertainty.contracts import JointLRAPlan
from bijux_pollenomics.analysis.lra.uncertainty.projection import project
from bijux_pollenomics_lra import api as engine_api
from bijux_pollenomics_lra.models.errors import ValidationError

from ..support import regional_draw_love_fixture, request_fixture
from ..test_publication_draws import _bundle, _pin
from ..uncertainty.test_contracts import fixture as joint_fixture
from ..uncertainty.test_contracts import update_base
from .test_point_age_request import point_request


@pytest.mark.parametrize(
    "bounds,support,accepted",
    [
        ((5400, 5600), [[5400, 5600]], True),
        ((5400, 5600), [[5600, 5600]], True),
        ((5400, 5600), [[5400, 5450], [5550, 5600]], True),
        ((5400, 5600), [[5399, 5400]], False),
        ((5400, 5600), [[5599, 5601]], False),
        ((5500, 5500), [[5500, 5500]], True),
        ((5500, 5500), [[5499, 5500]], False),
    ],
)
def test_interval_envelope_preserves_closed_support(
    tmp_path: Path,
    bounds: tuple[int, int],
    support: list[list[int]],
    accepted: bool,
) -> None:
    request = request_fixture(tmp_path)
    sample = request["regional"]["samples"][0]
    sample["age_support_bp"] = support
    request["temporal_matching"]["bins"][0].update(
        younger_bp=bounds[0], older_bp=bounds[1]
    )
    if not accepted:
        with pytest.raises(LRARefusal) as error:
            validate_request(request, input_root=tmp_path)
        assert error.value.reason_code == "sample_outside_declared_bin"
        return
    saved = validate_request(request, input_root=tmp_path).payload()
    assert saved["regional"]["samples"][0]["sample_id"] == "regional-1"
    assert saved["regional"]["samples"][0]["age_support_bp"] == support
    assert saved["temporal_matching"]["bins"][0]["bin_id"] == "test-bin"


@pytest.mark.parametrize(
    "bounds,point,accepted",
    [
        ((5400, 5600), 5399, False),
        ((5400, 5600), 5400, True),
        ((5400, 5600), 5500, True),
        ((5400, 5600), 5600, False),
        ((5500, 5500), 5500, False),
    ],
)
def test_point_membership_is_younger_closed_older_open(
    tmp_path: Path, bounds: tuple[int, int], point: int, accepted: bool
) -> None:
    request = point_request(tmp_path)
    request["regional"]["samples"][0]["age_points_bp"] = [point]
    request["temporal_matching"]["bins"][0].update(
        younger_bp=bounds[0], older_bp=bounds[1]
    )
    if not accepted:
        with pytest.raises(LRARefusal) as error:
            validate_request(request, input_root=tmp_path)
        assert error.value.reason_code == "sample_outside_declared_bin"
        return
    saved = validate_request(request, input_root=tmp_path).payload()
    assert saved["regional"]["samples"][0]["age_points_bp"] == [point]
    assert saved["regional"]["samples"][0]["sample_id"] == "regional-1"


def test_joint_allocation_keeps_closed_source_endpoints_distinct(
    tmp_path: Path,
) -> None:
    base, plan = joint_fixture(tmp_path)
    for role in ("regional", "local"):
        base[role]["samples"][0]["age_support_bp"] = [[100, 100]]
        base[role]["samples"][1]["age_support_bp"] = [[150, 200]]
    update_base(tmp_path, base, plan)
    plan["bins"].append(
        {
            "bin_id": "older",
            "younger_bp": 200,
            "older_bp": 300,
            "membership": "younger_closed_older_open",
        }
    )
    for draw in plan["realizations"]:
        draw["ages_by_sample_id"] = {
            "regional1": 100,
            "local1": 100,
            "regional2": 200,
            "local2": 200,
        }
    admitted = admit(JointLRAPlan.from_dict(plan), tmp_path)
    row, child, _ = project(admitted, base, plan["realizations"][0], plan["bins"][0])
    assert row["selected_samples"] == {"regional": ["regional1"], "local": ["local1"]}
    assert child is not None
    assert child["regional"]["samples"][0]["age_support_bp"] == [[100, 100]]
    assert child["temporal_matching"]["bins"] == [
        {"bin_id": "target", "younger_bp": 100, "older_bp": 200}
    ]
    assert base["regional"]["samples"][1]["age_support_bp"] == [[150, 200]]
    older_row, older_child, _ = project(
        admitted, base, plan["realizations"][0], plan["bins"][1]
    )
    assert older_row["selected_samples"] == {
        "regional": ["regional2"],
        "local": ["local2"],
    }
    assert older_child is not None
    assert older_child["temporal_matching"]["bins"] == [
        {"bin_id": "older", "younger_bp": 200, "older_bp": 300}
    ]
    assert older_child["regional"]["samples"][0]["age_support_bp"] == [[200, 200]]


def test_joint_realization_outside_closed_source_support_refuses(
    tmp_path: Path,
) -> None:
    _, plan = joint_fixture(tmp_path)
    for draw in plan["realizations"]:
        draw["ages_by_sample_id"] = {
            "regional1": 100,
            "local1": 100,
            "regional2": 251,
            "local2": 251,
        }
    with pytest.raises(
        LRARefusal, match="outside its original closed support"
    ) as error:
        admit(JointLRAPlan.from_dict(plan), tmp_path)
    assert error.value.reason_code == "invalid_joint_plan"


def test_joint_allocation_rejects_zero_width_bin(tmp_path: Path) -> None:
    _, plan = joint_fixture(tmp_path)
    plan["bins"][0]["older_bp"] = plan["bins"][0]["younger_bp"]
    with pytest.raises(LRARefusal) as error:
        JointLRAPlan.from_dict(plan)
    assert error.value.reason_code == "invalid_joint_plan"


def test_regional_draw_source_matches_authenticated_bin_bounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle, _ = _bundle(tmp_path)
    monkeypatch.setattr(
        publication_draws, "load_engine", lambda **_: SimpleNamespace(api=engine_api)
    )
    request = regional_draw_love_fixture(
        tmp_path, bundle=bundle, checksums_sha256=_pin(bundle)
    )
    accepted = validate_regional_draw_love_request(request, input_root=tmp_path)
    source = read_request_regional_draw_source(accepted, input_root=tmp_path)
    assert (source.bin_id, source.younger_bp, source.older_bp) == ("recent", 0, 100)
    with pytest.raises(ValidationError, match="younger < older"):
        replace(source, older_bp=source.younger_bp)
    for difference in ("younger", "older", "bin_id"):
        changed = deepcopy(request)
        band = changed["temporal_matching"]["bins"][0]
        if difference == "younger":
            band["younger_bp"] = 1
            changed["local"]["samples"][0]["age_support_bp"] = [[1, 100]]
        elif difference == "older":
            band["older_bp"] = 101
        else:
            band["bin_id"] = "different"
            changed["local"]["samples"][0]["bin_id"] = "different"
        with pytest.raises(LRARefusal) as error:
            validate_regional_draw_love_request(changed, input_root=tmp_path)
        assert error.value.reason_code == "regional_draw_time_mismatch"
